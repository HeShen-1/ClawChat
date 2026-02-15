#!/usr/bin/env python
"""ClawChat Runner 启动入口"""
import asyncio
import signal
import sys
from src.config import load_config
from src.llm import LLMClient
from src.agent import AgentRunner
from src.tools import ToolRegistry
from src.server.ws import RunnerServer


async def main():
    config = load_config()
    llm_config = config["llm"]
    
    print(f"LLM Provider: {llm_config['provider']}")
    print(f"LLM Model: {llm_config['model']}")
    print(f"API Key: {llm_config['api_key'][:10]}..." if llm_config['api_key'] else "API Key: (empty)")
    
    llm = LLMClient(
        provider=llm_config["provider"],
        model=llm_config["model"],
        api_key=llm_config["api_key"],
        extra_config={"endpoint": llm_config.get("endpoint")}
    )
    
    tools = ToolRegistry(config["security"]["file"])
    
    runner = AgentRunner(llm=llm, tools=tools)
    
    runner_config = config["runner"]
    server = RunnerServer(
        host=runner_config["host"],
        port=runner_config["port"],
        runner=runner
    )
    
    print(f"Runner server starting on {runner_config['host']}:{runner_config['port']}")
    await server.start()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nShutting down gracefully...")
        sys.exit(0)
