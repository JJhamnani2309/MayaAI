#!/usr/bin/env python3
"""Test script to verify Ollama think parameter format for Qwen models."""

import asyncio
import time
from ollama import AsyncClient

async def test_think_modes():
    client = AsyncClient(host="http://localhost:11434")

    test_message = "Hi, how are you?"
    messages = [{"role": "user", "content": test_message}]

    print("Testing Qwen 3.5:4b with different think modes...\n")

    # Test 1: Think enabled (default)
    print("=" * 50)
    print("TEST 1: Think mode enabled (think=true)")
    print("=" * 50)
    start = time.time()
    response_think_on = ""
    try:
        stream = await client.chat(
            model="qwen3.5:4b",
            messages=messages,
            stream=True,
            options={"think": True}
        )
        async for chunk in stream:
            response_think_on += chunk.message.content or ""
    except Exception as e:
        print(f"Error: {e}")
    elapsed_think_on = time.time() - start
    print(f"Time: {elapsed_think_on:.2f}s")
    print(f"Response length: {len(response_think_on)} chars")
    print(f"First 100 chars: {response_think_on[:100]}\n")

    # Test 2: Think disabled
    print("=" * 50)
    print("TEST 2: Think mode disabled (think=false)")
    print("=" * 50)
    start = time.time()
    response_think_off = ""
    try:
        stream = await client.chat(
            model="qwen3.5:4b",
            messages=messages,
            stream=True,
            options={"think": False}
        )
        async for chunk in stream:
            response_think_off += chunk.message.content or ""
    except Exception as e:
        print(f"Error: {e}")
    elapsed_think_off = time.time() - start
    print(f"Time: {elapsed_think_off:.2f}s")
    print(f"Response length: {len(response_think_off)} chars")
    print(f"First 100 chars: {response_think_off[:100]}\n")

    print("=" * 50)
    print("SUMMARY")
    print("=" * 50)
    print(f"Think ON:  {elapsed_think_on:.2f}s ({len(response_think_on)} chars)")
    print(f"Think OFF: {elapsed_think_off:.2f}s ({len(response_think_off)} chars)")
    print(f"Difference: {elapsed_think_on - elapsed_think_off:.2f}s")

    if elapsed_think_on > elapsed_think_off * 2:
        print("\n✅ Think parameter is WORKING - significant time difference")
    else:
        print("\n❌ Think parameter may NOT be working - minimal difference")
        print("   Trying alternative parameter names...")

if __name__ == "__main__":
    asyncio.run(test_think_modes())
