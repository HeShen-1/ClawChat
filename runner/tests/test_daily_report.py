"""
日报服务测试 - v4.0
"""
import pytest
from unittest.mock import Mock, AsyncMock
from src.services.daily_report import DailyReportService, DailyReport, NewsItem, TrendAnalysis


@pytest.mark.asyncio
async def test_generate_report():
    mock_tavily = Mock()
    mock_tavily.execute = AsyncMock(return_value=Mock(
        success=True,
        data={"results": [
            {"title": "GPT-5发布", "content": "OpenAI发布GPT-5模型", "url": "https://example.com/1"},
            {"title": "Claude更新", "content": "Anthropic更新Claude模型", "url": "https://example.com/2"}
        ]}
    ))
    
    service = DailyReportService(mock_tavily)
    await service.initialize()
    report = await service.generate_report()
    
    assert report.date is not None
    assert report.title == "AI每日日报"
    assert isinstance(report.ai_news, list)
    assert isinstance(report.hot_topics, list)
    assert report.is_enhanced is True
    await service.shutdown()


@pytest.mark.asyncio
async def test_generate_report_empty_results():
    mock_tavily = Mock()
    mock_tavily.execute = AsyncMock(return_value=Mock(
        success=False,
        data=None,
        error="API error"
    ))
    
    service = DailyReportService(mock_tavily)
    await service.initialize()
    report = await service.generate_report()
    
    assert report.date is not None
    assert report.ai_news == []
    assert report.hot_topics == []
    await service.shutdown()


def test_classify_news():
    service = DailyReportService(None)
    
    assert service._classify_news("GPT-5发布", "OpenAI发布新模型") == "大模型"
    assert service._classify_news("AI研究突破", "arXiv论文") == "AI研究"
    assert service._classify_news("随机内容", "无关信息") == "综合"


def test_calculate_importance():
    service = DailyReportService(None)
    
    high_score = service._calculate_importance("GPT-5重大突破", "OpenAI发布GPT-5", "大模型")
    assert high_score >= 0.7
    
    low_score = service._calculate_importance("普通新闻", "一般内容", "综合")
    assert low_score < 0.7


def test_extract_entities():
    service = DailyReportService(None)
    
    entities = service._extract_entities("OpenAI发布GPT-5，Google也跟进")
    assert "OpenAI" in entities


def test_is_duplicate():
    service = DailyReportService(None)
    
    assert not service._is_duplicate("Test Title", "https://example.com/1")
    service._add_to_seen("Test Title", "https://example.com/1")
    
    assert service._is_duplicate("Test Title", "https://example.com/1")


@pytest.mark.asyncio
async def test_generate_tips():
    service = DailyReportService(None)
    
    tips = await service._generate_tips()
    assert tips is not None
    assert len(tips) > 0


def test_generate_basic_insights():
    service = DailyReportService(None)
    
    news_list = [
        NewsItem(title="GPT-5", url="", content="", category="大模型"),
        NewsItem(title="Claude", url="", content="", category="大模型"),
        NewsItem(title="Research", url="", content="", category="AI研究"),
    ]
    
    insights = service._generate_basic_insights(news_list)
    assert len(insights) > 0
