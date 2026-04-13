"""Claude API report generator - converts structured analysis into natural language."""

import logging
import time
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from app.config import settings
from app.core.locale import LocaleConfig
from app.services.ai.prompt_templates import render_module_prompt
from app.services.analysis.base import AlertItem, FullAnalysisResult

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).parent.parent.parent / "templates" / "prompts"
_jinja_env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=False)

LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "es": "Spanish",
    "ta": "Tamil",
    "te": "Telugu",
    "mr": "Marathi",
}


class ReportGenerator:
    """Generates natural-language reports using Claude API."""

    def __init__(self, locale: LocaleConfig, model: str = "claude-sonnet-4-20250514"):
        self.locale = locale
        self.model = model

    async def generate(
        self,
        analysis: FullAnalysisResult,
        tenant_name: str = "Your Business",
        language: str = "en",
        verbosity: str = "medium",
        tone: str = "professional",
        comparison_period: str = "previous_day",
    ) -> dict:
        """Generate a natural-language report from analysis results.

        Returns:
            Dict with keys: narrative, executive_summary, model, token_usage, generation_time_ms
        """
        start_time = time.time()

        # Build the prompt
        user_prompt = self._build_prompt(
            analysis=analysis,
            tenant_name=tenant_name,
            language=language,
            verbosity=verbosity,
            tone=tone,
            comparison_period=comparison_period,
        )

        system_prompt = (
            "You are an AI business report generator. You analyze structured business data "
            "and produce clear, actionable daily reports for SME business owners. "
            "You are accurate with numbers - never fabricate or hallucinate data. "
            "If data is missing for a section, clearly state that no data was available. "
            "Always use the exact numbers provided in the analysis data."
        )

        # Call Claude API
        try:
            narrative = await self._call_claude(system_prompt, user_prompt)
        except Exception as e:
            logger.error("Claude API failed, using fallback: %s", str(e))
            narrative = self._generate_fallback(analysis)

        # Extract executive summary (first paragraph or verdict line)
        executive_summary = self._extract_executive_summary(narrative)

        generation_time_ms = int((time.time() - start_time) * 1000)

        return {
            "narrative": narrative,
            "executive_summary": executive_summary,
            "model": self.model,
            "token_usage": getattr(self, "_last_token_usage", None),
            "generation_time_ms": generation_time_ms,
        }

    def _build_prompt(
        self,
        analysis: FullAnalysisResult,
        tenant_name: str,
        language: str,
        verbosity: str,
        tone: str,
        comparison_period: str,
    ) -> str:
        """Build the full user prompt from analysis results and template."""
        # Render each module section
        module_sections = []
        for module_name, module_result in analysis.modules.items():
            section = render_module_prompt(module_result)
            module_sections.append(section)

        # Render cross-module alerts
        cross_alerts = [a.model_dump() for a in analysis.cross_module_alerts]

        # Render the master template
        template = _jinja_env.get_template("full_report.j2")
        return template.render(
            tenant_name=tenant_name,
            report_date=analysis.report_date.isoformat(),
            currency_symbol=self.locale.currency_symbol,
            currency_code=self.locale.currency_code,
            date_format=self.locale.date_format,
            number_format=self.locale.number_format,
            tax_regime=self.locale.tax_regime,
            language=language,
            language_name=LANGUAGE_NAMES.get(language, language),
            verbosity=verbosity,
            tone=tone,
            comparison_period=comparison_period,
            module_sections=module_sections,
            cross_module_alerts=cross_alerts,
        )

    async def _call_claude(self, system_prompt: str, user_prompt: str) -> str:
        """Call Claude API with prompt caching and retry."""
        import anthropic

        api_key = settings.anthropic_api_key.get_secret_value()
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not configured")

        client = anthropic.AsyncAnthropic(api_key=api_key)

        try:
            response = await client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=[
                    {
                        "type": "text",
                        "text": system_prompt,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[{"role": "user", "content": user_prompt}],
            )

            self._last_token_usage = {
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
                "cache_creation_input_tokens": getattr(
                    response.usage, "cache_creation_input_tokens", 0
                ),
                "cache_read_input_tokens": getattr(
                    response.usage, "cache_read_input_tokens", 0
                ),
            }

            return response.content[0].text

        except anthropic.APIStatusError as e:
            logger.error("Claude API error %d: %s", e.status_code, str(e))
            raise
        except Exception as e:
            logger.error("Claude API call failed: %s", str(e))
            raise

    def _generate_fallback(self, analysis: FullAnalysisResult) -> str:
        """Generate a template-based report when Claude API is unavailable."""
        lines = [
            f"# Daily Business Report - {analysis.report_date.isoformat()}",
            "",
            "*Note: AI-generated narrative is temporarily unavailable. Below is an automated summary.*",
            "",
        ]

        for module_name, module_result in analysis.modules.items():
            section = render_module_prompt(module_result)
            lines.append(section)
            lines.append("")

        if analysis.cross_module_alerts:
            lines.append("## Cross-Module Alerts")
            for alert in analysis.cross_module_alerts:
                lines.append(f"- [{alert.severity.upper()}] {alert.title}: {alert.description}")
            lines.append("")

        # Collect all alerts
        all_alerts = []
        for mod in analysis.modules.values():
            all_alerts.extend(mod.alerts)
        all_alerts.extend(analysis.cross_module_alerts)

        if all_alerts:
            critical = [a for a in all_alerts if a.severity == "critical"]
            warnings = [a for a in all_alerts if a.severity == "warning"]

            if critical:
                lines.append(f"## Action Required: {len(critical)} critical alert(s)")
                for a in critical:
                    lines.append(f"- 🔴 {a.title}: {a.description}")
            if warnings:
                lines.append(f"## Warnings: {len(warnings)} warning(s)")
                for a in warnings:
                    lines.append(f"- ⚠️ {a.title}: {a.description}")
        else:
            lines.append("No alerts requiring immediate action.")

        return "\n".join(lines)

    def _extract_executive_summary(self, narrative: str) -> str:
        """Extract the executive summary / verdict from the generated narrative."""
        lines = narrative.strip().split("\n")
        summary_lines = []
        for line in lines:
            stripped = line.strip()
            if not stripped:
                if summary_lines:
                    break
                continue
            summary_lines.append(stripped)
            # Stop after first meaningful paragraph (verdict + highlights)
            if len(summary_lines) >= 5:
                break
        return "\n".join(summary_lines)
