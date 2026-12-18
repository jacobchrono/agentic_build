"""Scripted demonstration using the real committee. No model or approval."""

from .engine import Assessment, Control, Decision, Finding, Plan, Revision
from .model import Config


class Scripted:
    cfg = Config(provider="mock", model="offline-test")

    async def ask(self, db, t, instruction, context, schema):
        citation = (context.get("citations") or [None])[0]
        if schema == Plan:
            return Plan(specialist="News", question="Test plan")
        if schema == Assessment:
            return Assessment(
                citation=citation,
                follow_up="Data",
                rationale="Test gap",
                question="Verify",
            )
        if schema == Revision:
            return Revision(delegate="Quant", question="Test revision")
        if issubclass(schema, Finding):
            fields = {}
            if "request_evidence" in schema.model_fields:
                fields["request_evidence"] = "none"
            if "changed" in schema.model_fields:
                fields.update(
                    changed="Reduced conviction",
                    justification="Sensitivity warrants caution",
                )
            return schema(
                citation=citation,
                conclusion="Scripted demonstration by "
                + t["agent"]
                + " "
                + t.get("stage", ""),
                interpretation="opinion",
                disagrees_with=[],
                **fields,
            )
        if schema == Control:
            return Control(
                citation=citation,
                decision="veto" if t["agent"] == "Risk" else "pass",
                reason="Offline demonstration veto",
            )
        if schema == Decision:
            return Decision(
                citation=citation, stance="positive", thesis="Test", invalidation="Test"
            )
        return schema(tool=schema.model_json_schema()["properties"]["tool"]["enum"][0])
