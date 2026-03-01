"""
Tavily搜索工具 - 用于获取AI领域资讯
"""

import aiohttp
from typing import Optional, Dict, Any, List
from .base import BaseTool
from .schema import ToolSchema, ToolResult, ToolParameter, ToolCategory


class TavilySearchTool(BaseTool):
    """Tavily搜索工具"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.tavily.com"
    
    @property
    def schema(self) -> ToolSchema:
        return ToolSchema(
            name="tavily_search",
            description="使用Tavily搜索AI领域的最新资讯和热点事件。参数: query - 搜索关键词, max_results - 最大结果数(默认5)",
            parameters=[
                ToolParameter(
                    name="query",
                    type="string",
                    description="搜索关键词，如'AI news', '人工智能热点', 'GPT最新动态'"
                ),
                ToolParameter(
                    name="max_results",
                    type="integer",
                    description="返回结果数量，默认5",
                    required=False,
                    default=5
                )
            ],
            category=ToolCategory.NETWORK
        )
    
    async def execute(self, query: str, max_results: int = 5) -> ToolResult:
        try:
            async with aiohttp.ClientSession() as session:
                payload = {
                    "api_key": self.api_key,
                    "query": query,
                    "max_results": max_results,
                    "search_depth": "basic",
                    "include_answer": True,
                    "include_raw_content": False,
                }
                
                async with session.post(
                    f"{self.base_url}/search",
                    json=payload
                ) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        return ToolResult(
                            success=False,
                            output="",
                            error=f"Tavily API error: {resp.status} - {error_text}"
                        )
                    
                    data = await resp.json()
                    results = data.get("results", [])
                    answer = data.get("answer", "")
                    
                    output_lines = [f"搜索结果: {query}", ""]
                    
                    if answer:
                        output_lines.append(f"摘要: {answer}")
                        output_lines.append("")
                    
                    for i, item in enumerate(results[:max_results], 1):
                        output_lines.append(f"{i}. {item.get('title', 'No title')}")
                        output_lines.append(f"   来源: {item.get('url', '')}")
                        content = item.get('content', '')
                        if content:
                            output_lines.append(f"   内容: {content[:200]}...")
                        output_lines.append("")
                    
                    return ToolResult(
                        success=True,
                        output="\n".join(output_lines),
                        data={"results": results, "answer": answer}
                    )
                    
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"Tavily搜索失败: {str(e)}"
            )


class TavilyNewsTool(BaseTool):
    """Tavily新闻工具 - 获取AI领域每日新闻"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.tavily.com"
    
    @property
    def schema(self) -> ToolSchema:
        return ToolSchema(
            name="tavily_news",
            description="获取AI领域每日新闻和热点。参数: topic - 主题(默认'AI'), days - 天数(默认1)",
            parameters=[
                ToolParameter(
                    name="topic",
                    type="string",
                    description="新闻主题，如'AI', '人工智能', 'GPT', '机器学习'",
                    required=False,
                    default="AI"
                ),
                ToolParameter(
                    name="days",
                    type="integer",
                    description="获取最近几天的新闻，默认1天",
                    required=False,
                    default=1
                )
            ],
            category=ToolCategory.NETWORK
        )
    
    async def execute(self, topic: str = "AI", days: int = 1) -> ToolResult:
        try:
            async with aiohttp.ClientSession() as session:
                query = f"{topic} latest news updates {days} day"
                
                payload = {
                    "api_key": self.api_key,
                    "query": query,
                    "max_results": 10,
                    "search_depth": "advanced",
                    "include_answer": True,
                    "include_raw_content": False,
                    "days": days,
                }
                
                async with session.post(
                    f"{self.base_url}/search",
                    json=payload
                ) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        return ToolResult(
                            success=False,
                            output="",
                            error=f"Tavily API error: {resp.status}"
                        )
                    
                    data = await resp.json()
                    results = data.get("results", [])
                    answer = data.get("answer", "")
                    
                    return ToolResult(
                        success=True,
                        output="",
                        data={"results": results, "answer": answer, "topic": topic}
                    )
                    
        except Exception as e:
            return ToolResult(
                success=False,
                output="",
                error=f"获取新闻失败: {str(e)}"
            )


__all__ = ["TavilySearchTool", "TavilyNewsTool"]
