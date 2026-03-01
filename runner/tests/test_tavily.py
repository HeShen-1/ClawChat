"""
Tavily工具测试
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from src.tools.tavily import TavilySearchTool, TavilyNewsTool


def make_async_context_manager(return_value):
    mock_cm = MagicMock()
    mock_cm.__aenter__ = AsyncMock(return_value=return_value)
    mock_cm.__aexit__ = AsyncMock(return_value=None)
    return mock_cm


class TestTavilySearchTool:
    @pytest.mark.asyncio
    async def test_tavily_search_schema(self):
        tool = TavilySearchTool(api_key="test_key")
        schema = tool.schema
        assert schema.name == "tavily_search"
        assert len(schema.parameters) == 2
        assert schema.parameters[0].name == "query"
        assert schema.parameters[0].required == True

    @pytest.mark.asyncio
    async def test_tavily_search_execute_success(self):
        tool = TavilySearchTool(api_key="test_key")
        
        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            "results": [
                {
                    "title": "AI News Today",
                    "url": "https://example.com/ai-news",
                    "content": "Latest AI developments..."
                }
            ],
            "answer": "AI is advancing rapidly"
        })
        
        mock_session = MagicMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session.post = MagicMock(return_value=make_async_context_manager(mock_response))
        
        with patch('aiohttp.ClientSession', return_value=mock_session):
            result = await tool.execute(query="AI news", max_results=5)
            
            assert result.success == True
            assert "AI News Today" in result.output

    @pytest.mark.asyncio
    async def test_tavily_search_execute_failure(self):
        tool = TavilySearchTool(api_key="test_key")
        
        mock_response = MagicMock()
        mock_response.status = 401
        mock_response.text = AsyncMock(return_value="Unauthorized")
        
        mock_session = MagicMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session.post = MagicMock(return_value=make_async_context_manager(mock_response))
        
        with patch('aiohttp.ClientSession', return_value=mock_session):
            result = await tool.execute(query="AI news", max_results=5)
            
            assert result.success == False
            assert "401" in result.error


class TestTavilyNewsTool:
    @pytest.mark.asyncio
    async def test_tavily_news_schema(self):
        tool = TavilyNewsTool(api_key="test_key")
        schema = tool.schema
        assert schema.name == "tavily_news"
        assert schema.parameters[0].default == "AI"

    @pytest.mark.asyncio
    async def test_tavily_news_execute(self):
        tool = TavilyNewsTool(api_key="test_key")
        
        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.json = AsyncMock(return_value={
            "results": [
                {
                    "title": "GPT-5 Released",
                    "url": "https://example.com/gpt5",
                    "content": "OpenAI announces GPT-5..."
                }
            ],
            "answer": "Major AI news today"
        })
        
        mock_session = MagicMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=None)
        mock_session.post = MagicMock(return_value=make_async_context_manager(mock_response))
        
        with patch('aiohttp.ClientSession', return_value=mock_session):
            result = await tool.execute(topic="GPT", days=1)
            
            assert result.success == True
            assert result.data["topic"] == "GPT"
