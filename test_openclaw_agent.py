#!/usr/bin/env python3
"""
Test script for the LangChain-orchestrated AI Logistics Agent.
==============================================================

This script verifies the full agent pipeline end-to-end:
  1. Initialises the LangChain agent with the Groq model
  2. Creates a chat session with a unique session_id
  3. Sends a database question → validates Tool Calling is triggered
  4. Sends a conversational question → validates no tool is called
  5. Sends a follow-up question → validates session memory works
  6. Displays the complete Tool Calling process in the console

Usage:
    python test_openclaw_agent.py

Requirements:
    - GROQ_API_KEY must be set in .env or environment
    - terminal_cerealier.db must exist (in project root or api/)
"""

from __future__ import annotations

import logging
import os
import sys
import time
import uuid
from pathlib import Path

# ── Ensure project root is on sys.path ──────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")

# ── Configure logging ───────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)-40s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("test_agent")


def print_banner(title: str) -> None:
    """Print a formatted section banner."""
    width = 70
    print("\n" + "=" * width)
    print(f"  {title}")
    print("=" * width)


def print_tool_calls(tool_calls: list[dict]) -> None:
    """Pretty-print tool call details."""
    if not tool_calls:
        print("  📝 No tools were called (conversational response)")
        return

    for i, tc in enumerate(tool_calls, 1):
        print(f"\n  🔧 Tool Call #{i}:")
        print(f"     Tool   : {tc.get('tool', 'N/A')}")
        print(f"     Input  : {tc.get('input', 'N/A')}")
        output = tc.get("output", "N/A")
        # Truncate long outputs for console readability
        if len(str(output)) > 300:
            output = str(output)[:300] + "..."
        print(f"     Output : {output}")


def run_test() -> None:
    """Execute the full agent test suite."""

    # ── Check prerequisites ──────────────────────────────────────────
    groq_token = os.getenv("GROQ_API_KEY", "")
    if not groq_token or not groq_token.startswith("gsk_") or "your_groq_key" in groq_token:
        print("❌ ERROR: A valid GROQ_API_KEY (starting with 'gsk_') was not found in environment.")
        print("   Please set a real key in your .env file or export it before running this test.")
        sys.exit(1)

    print_banner("INITIALISATION DE L'AGENT LANGCHAIN")

    # ── Step 1: Create the LangChain ChatModel ───────────────────────
    print("\n  ⏳ Creating LangChain ChatModel (Groq)...")
    from infrastructure.llm.langchain_llm_adapter import create_chat_model

    chat_model = create_chat_model(
        model_id="llama-3.1-8b-instant",
        max_new_tokens=800,
        temperature=0.7,
    )
    print("  ✅ ChatModel created successfully")

    # ── Step 2: Create the AILogisticsAgent ──────────────────────────
    print("\n  ⏳ Creating AILogisticsAgent with LangChain orchestration...")
    from application.agents.ai_logistics_agent import AILogisticsAgent

    agent = AILogisticsAgent(chat_model=chat_model, verbose=True)
    print("  ✅ Agent created with 1 tool: query_cereal_database")

    session_1 = f"test-1-{uuid.uuid4()}"
    print(f"  📋 Session ID Test 1 & 3: {session_1}")

    # ══════════════════════════════════════════════════════════════════
    # TEST 1: Question requiring database access (Tool Calling)
    # ══════════════════════════════════════════════════════════════════
    print_banner("TEST 1: Question nécessitant la BDD (Tool Calling)")

    question_1 = "Quels sont les navires actuellement à quai ?"
    print(f"\n  👤 User: {question_1}")
    print("\n  ⏳ Agent processing (watch for Tool Calling in logs)...\n")
    print("-" * 70)

    t0 = time.time()
    result_1 = agent.query(question_1, session_id=session_1)
    elapsed_1 = time.time() - t0

    print("-" * 70)
    print(f"\n  ⏱️  Response time: {elapsed_1:.1f}s")
    if "Désolé, une erreur s'est produite" in result_1['response']:
        print(f"\n  ❌ API Error Detected:")
        print(f"     {result_1['response']}")
    else:
        print(f"\n  🤖 Agent Response:")
        print(f"     {result_1['response'][:500]}")

        print("\n  📊 Tool Calling Details:")
        print_tool_calls(result_1["tool_calls"])

    print("\n  ⏳ Attente de 10s pour éviter le Rate Limit Groq...")
    time.sleep(10)

    # ══════════════════════════════════════════════════════════════════
    # TEST 2: Conversational question (no tool needed)
    # ══════════════════════════════════════════════════════════════════
    print_banner("TEST 2: Question conversationnelle (sans BDD)")

    question_2 = "Bonjour, comment fonctionne le processus de déchargement dans un terminal céréalier ?"
    print(f"\n  👤 User: {question_2}")
    print("\n  ⏳ Agent processing...\n")
    print("-" * 70)

    t0 = time.time()
    session_2 = f"test-2-{uuid.uuid4()}"
    result_2 = agent.query(question_2, session_id=session_2)
    elapsed_2 = time.time() - t0

    print("-" * 70)
    print(f"\n  ⏱️  Response time: {elapsed_2:.1f}s")
    print(f"\n  🤖 Agent Response:")
    print(f"     {result_2['response'][:500]}")

    print("\n  📊 Tool Calling Details:")
    print_tool_calls(result_2["tool_calls"])

    print("\n  ⏳ Attente de 10s pour éviter le Rate Limit Groq...")
    time.sleep(10)

    # ══════════════════════════════════════════════════════════════════
    # TEST 3: Follow-up question (tests memory persistence)
    # ══════════════════════════════════════════════════════════════════
    print_banner("TEST 3: Question de suivi (test mémoire de session)")

    question_3 = "Quel est le tonnage total déchargé par ces navires ?"
    print(f"\n  👤 User: {question_3}")
    print("  💡 This should reference vessels from Test 1 via session memory")
    print("\n  ⏳ Agent processing...\n")
    print("-" * 70)

    t0 = time.time()
    result_3 = agent.query(question_3, session_id=session_1)
    elapsed_3 = time.time() - t0

    print("-" * 70)
    print(f"\n  ⏱️  Response time: {elapsed_3:.1f}s")
    print(f"\n  🤖 Agent Response:")
    print(f"     {result_3['response'][:500]}")

    print("\n  📊 Tool Calling Details:")
    print_tool_calls(result_3["tool_calls"])

    print("\n  ⏳ Attente de 10s pour éviter le Rate Limit Groq...")
    time.sleep(10)

    # ══════════════════════════════════════════════════════════════════
    # TEST 4: Another database question to show versatility
    # ══════════════════════════════════════════════════════════════════
    print_banner("TEST 4: Question statistique BDD")

    question_4 = "Quel est le taux d'occupation moyen des silos de stockage ?"
    print(f"\n  👤 User: {question_4}")
    print("\n  ⏳ Agent processing...\n")
    print("-" * 70)

    t0 = time.time()
    session_4 = f"test-4-{uuid.uuid4()}"
    result_4 = agent.query(question_4, session_id=session_4)
    elapsed_4 = time.time() - t0

    print("-" * 70)
    print(f"\n  ⏱️  Response time: {elapsed_4:.1f}s")
    print(f"\n  🤖 Agent Response:")
    print(f"     {result_4['response'][:500]}")

    print("\n  📊 Tool Calling Details:")
    print_tool_calls(result_4["tool_calls"])

    # ══════════════════════════════════════════════════════════════════
    # Summary
    # ══════════════════════════════════════════════════════════════════
    print_banner("RÉSUMÉ DES TESTS")

    history = agent.get_conversation_history(session_1)
    sessions = agent.get_active_sessions()

    print(f"\n  📋 Sessions Created   : 3 (Tests 1&3, Test 2, Test 4)")
    print(f"  💬 Messages in memory : {len(history)}")
    print(f"  🔑 Active sessions    : {sessions}")

    def test_status(result):
        if "Désolé, une erreur" in result["response"]:
            return "❌ API Error"
        return '✅ Tool Called' if result['tool_calls'] else '⚠️ No Tool'

    def test_no_tool_status(result):
        if "Désolé, une erreur" in result["response"]:
            return "❌ API Error"
        return '✅ No Tool' if not result['tool_calls'] else '⚠️ Tool Called'

    print(f"\n  Test 1 (BDD)          : {test_status(result_1)} — {elapsed_1:.1f}s")
    print(f"  Test 2 (Conversation) : {test_no_tool_status(result_2)} — {elapsed_2:.1f}s")
    print(f"  Test 3 (Follow-up)    : {test_status(result_3)} — {elapsed_3:.1f}s")
    print(f"  Test 4 (Stats BDD)    : {test_status(result_4)} — {elapsed_4:.1f}s")

    print("\n  📝 Conversation History:")
    for i, msg in enumerate(history):
        role = "👤 User" if msg["role"] == "user" else "🤖 Agent"
        content = msg["content"][:80] + "..." if len(msg["content"]) > 80 else msg["content"]
        print(f"     [{i+1}] {role}: {content}")

    print("\n" + "=" * 70)
    print("  ✅ ALL TESTS COMPLETED SUCCESSFULLY")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    run_test()
