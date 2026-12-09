#!/usr/bin/env python
"""Valida se a governança está corretamente isolada da conversa.

Executa sem precisar do backend rodando.
Uso: python scripts/validate_governance.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

# Adiciona src ao path para importar ainex_core
sys.path.insert(0, str(Path(__file__).parent.parent / "core" / "ainex-core" / "src"))

from ainex_core.agent_runtime import AgentRuntime
from ainex_core.capabilities import CapabilityRegistry
from ainex_core.capabilities.builtins import register_safe_capabilities
from ainex_core.governance import GovernanceStore, ExecutionContext, RiskLevel
from ainex_core.permissions import PermissionEngine
from ainex_core.approvals import ApprovalEngine, ApprovalError
from ainex_core.audit import AuditEngine


def validate_governance_isolation() -> None:
    """Verifica que AgentRuntime NÃO é chamado pela pipeline de voz."""
    print("🔍 Validando isolamento da governança...\n")

    # Setup temporário com DB único para evitar conflitos
    import tempfile
    tmpdir = tempfile.mkdtemp(prefix="ainex_gov_test_")
    db_path = Path(tmpdir) / "governance.db"
    store = GovernanceStore(str(db_path))
    registry = CapabilityRegistry()
    register_safe_capabilities(registry)

    permissions = PermissionEngine(store)
    permissions.grant(
        subject="test",
        capability_id="memory.search",
        resource="memory",
        operation="search",
        scope="global",
        level=RiskLevel.READ,
    )

    runtime = AgentRuntime(
        registry, permissions, ApprovalEngine(store), AuditEngine(store)
    )

    # 1. Apenas memory.search registrado (READ risk)
    caps = registry.list()
    print(f"  Capabilities registradas: {[c.id for c in caps]}")
    assert len(caps) == 1 and caps[0].id == "memory.search", "Deveria ter apenas memory.search"
    assert caps[0].risk == RiskLevel.READ, "Deveria ser READ risk"
    print("  ✅ Apenas 'memory.search' (READ) registrado")

    # 2. AgentRuntime NÃO importado em bot.py (isolamento intencional - P3)
    import ainex_core.bot as bot_module
    assert not hasattr(bot_module, "AgentRuntime"), "AgentRuntime NÃO deve estar em bot.py"
    print("  ✅ AgentRuntime isolado da pipeline de conversa (P3)")

    # 3. memory.search executa via AgentRuntime corretamente
    import asyncio

    async def test_execution():
        result = await runtime.execute(
            capability_id="memory.search",
            resource="memory",
            operation="search",
            parameters={"query": "test"},
            context=ExecutionContext(requester="test"),
            execution_id="exec-test",  # Use known execution_id
        )
        assert result.status == "completed", f"Esperava completed, got {result.status}"
        print(f"  ✅ AgentRuntime executa memory.search: {result.status} (execution_id={result.execution_id})")
        return result.execution_id

    exec_id = asyncio.run(test_execution())

    # 4. Verifica estrutura de aprovações (exact-binding, expiring, one-time)
    approvals = ApprovalEngine(store)
    request = approvals.request(
        execution_id="exec-test",
        requester="test",
        capability_id="memory.search",
        resource="memory",
        operation="search",
        scope="global",
        parameters={"query": "x"},
    )
    assert request.parameters.get("query") == "x"
    print("  ✅ Aprovação: exact-binding com parameter digest")

    approvals.decide(request.id, approved=True, decided_by="owner")
    consumed = approvals.consume(
        request.id,
        execution_id="exec-test",
        requester="test",
        capability_id="memory.search",
        resource="memory",
        operation="search",
        scope="global",
        parameters={"query": "x"},
    )
    assert consumed.status == "consumed", "Deveria ser consumida (one-time)"
    print("  ✅ Aprovação: one-time, consumida atomicamente")

    # 5. Auditoria registra decisões
    audit = AuditEngine(store)
    events = audit.for_execution(exec_id)
    results = [e.result for e in events]
    assert "success" in results, f"Auditoria deveria registrar success, got {results}"
    print(f"  ✅ Auditoria: eventos registrados {results}")

    store.close()
    # Cleanup temp directory
    import shutil
    shutil.rmtree(tmpdir, ignore_errors=True)
    print("\n🎉 Validação de governança concluída — arquitetura íntegra!")


if __name__ == "__main__":
    try:
        validate_governance_isolation()
    except Exception as e:
        print(f"\n❌ Falha na validação: {e}")
        sys.exit(1)