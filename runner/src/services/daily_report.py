"""
AI每日日报生成服务 - 专业增强版
利用LLM进行智能内容分析和洞察生成
"""

import asyncio
import re
import json
from datetime import datetime, timedelta, date
from typing import Optional, Dict, Any, List, Tuple, Set, Callable, Awaitable
from dataclasses import dataclass, field
from collections import Counter

from .base import BaseService
from .feishu_drive import FeishuDriveService, FeishuDriveConfig
from .dingtalk_drive import DingtalkDriveService, DingtalkDriveConfig
from ..utils import log_info, log_error


@dataclass
class NewsItem:
    """新闻条目"""
    title: str
    url: str
    content: str
    category: str = "综合"
    importance_score: float = 0.5
    source: str = ""
    summary: str = ""
    related_entities: List[str] = field(default_factory=list)


@dataclass
class TrendAnalysis:
    """趋势分析"""
    keywords: List[Tuple[str, int]]
    categories: Dict[str, int]
    sentiment: str
    key_insights: List[str]
    emerging_topics: List[str]
    market_signals: List[str]


@dataclass
class DailyReport:
    date: str
    title: str
    ai_news: List[NewsItem]
    hot_topics: List[Dict[str, str]]
    trend_analysis: TrendAnalysis
    summary: str
    deep_insights: List[str]
    recommendations: List[str]
    statistics: Dict[str, Any]
    tips: str
    highlight_story: Optional[str] = None
    highlight_analysis: str = ""
    recommendations_investor: List[str] = field(default_factory=list)
    recommendations_enterprise: List[str] = field(default_factory=list)
    recommendations_developer: List[str] = field(default_factory=list)
    recommendations_policy: List[str] = field(default_factory=list)
    is_enhanced: bool = False


class DailyReportService(BaseService):
    """专业版日报生成服务 - 利用LLM增强内容质量"""
    
    name = "daily_report"
    version = "4.2.0"
    
    SEARCH_QUERIES = [
        ("AI大模型", "GPT Claude Gemini DeepSeek 大模型 最新动态"),
        ("AI研究突破", "AI人工智能 研究突破 论文 arXiv 最新"),
        ("AI产品发布", "AI产品 发布 上线 新功能 更新"),
        ("AI行业动态", "AI人工智能 行业 公司 融资 投资"),
        ("AI技术前沿", "AI技术 机器学习 深度学习 前沿 进展"),
    ]
    
    CATEGORIES = {
        "大模型": ["GPT", "LLM", "Claude", "Gemini", "Qwen", "DeepSeek", "模型", "大语言模型", "ChatGPT", "GPT-4", "GPT-5"],
        "机器学习": ["机器学习", "ML", "训练", "fine-tuning", "微调", "神经网络", "深度学习"],
        "计算机视觉": ["CV", "视觉", "图像", "视频生成", "Stable Diffusion", "Midjourney", "Sora"],
        "自然语言处理": ["NLP", "文本", "语言模型", "翻译", "摘要", "对话"],
        "AI应用": ["应用", "产品", "发布", "推出", "上线", "集成", "Copilot"],
        "AI伦理": ["伦理", "安全", "监管", "政策", "风险", "对齐", "AI安全"],
        "AI研究": ["研究", "论文", "arXiv", "突破", "创新", "实验室"],
        "AI商业": ["融资", "投资", "收购", "IPO", "估值", "商业化"],
        "AI硬件": ["芯片", "GPU", "NVIDIA", "算力", "训练成本"],
    }
    
    IMPORTANT_ENTITIES = {
        "OpenAI", "Anthropic", "Google", "DeepMind", "Meta AI", "Microsoft", 
        "NVIDIA", "百度", "阿里巴巴", "腾讯", "字节跳动", "华为",
        "GPT-4", "GPT-5", "Claude", "Gemini", "Llama", "Qwen", "DeepSeek",
        "Sora", "DALL-E", "Midjourney", "Stable Diffusion",
    }
    
    def __init__(self, tavily_tool, llm_gateway=None, feishu_drive_config: Optional[Dict] = None, dingtalk_drive_config: Optional[Dict] = None):
        super().__init__()
        self.tavily_tool = tavily_tool
        self.llm_gateway = llm_gateway
        self._seen_titles: Set[str] = set()
        self._seen_urls: Set[str] = set()
        self._feishu_drive: Optional[FeishuDriveService] = None
        self._feishu_drive_config = feishu_drive_config
        self._dingtalk_drive: Optional[DingtalkDriveService] = None
        self._dingtalk_drive_config = dingtalk_drive_config
        self._last_report_date: Optional[str] = None
        self._last_report: Optional[DailyReport] = None
    
    async def initialize(self) -> None:
        log_info("DailyReportService", "Professional service initialized v4.2")
        
        if self._feishu_drive_config:
            try:
                config = FeishuDriveConfig(
                    app_id=self._feishu_drive_config.get("app_id", ""),
                    app_secret=self._feishu_drive_config.get("app_secret", ""),
                    domain=self._feishu_drive_config.get("domain", "feishu")
                )
                self._feishu_drive = FeishuDriveService(config)
                await self._feishu_drive.initialize()
                log_info("DailyReportService", "Feishu drive service initialized")
            except Exception as e:
                log_error("DailyReportService", f"Failed to initialize feishu drive: {e}")
        
        if self._dingtalk_drive_config:
            try:
                config = DingtalkDriveConfig(
                    app_key=self._dingtalk_drive_config.get("app_key", ""),
                    app_secret=self._dingtalk_drive_config.get("app_secret", ""),
                    folder_name=self._dingtalk_drive_config.get("folder_name", "AI日报")
                )
                self._dingtalk_drive = DingtalkDriveService(config)
                await self._dingtalk_drive.initialize()
                log_info("DailyReportService", "Dingtalk drive service initialized")
            except Exception as e:
                log_error("DailyReportService", f"Failed to initialize dingtalk drive: {e}")
    
    async def shutdown(self) -> None:
        if self._feishu_drive:
            await self._feishu_drive.shutdown()
        if self._dingtalk_drive:
            await self._dingtalk_drive.shutdown()
        log_info("DailyReportService", "Service shutdown")
    
    def _normalize_text(self, text: str) -> str:
        """标准化文本用于去重"""
        return re.sub(r'\s+', '', text.lower())
    
    def _parse_date_from_text(self, text: str) -> Optional[date]:
        """从文本中解析日期，支持多种格式
        
        支持的格式：
        - YYYY-MM-DD
        - YYYY年MM月DD日
        - MM月DD日 (默认当前年份)
        - YYYY/MM/DD
        - MM/DD (默认当前年份)
        - X天前
        - 昨天/昨日
        - 今天/今日
        """
        if not text:
            return None
        
        today = datetime.now().date()
        text = text.strip()
        
        if '今天' in text or '今日' in text:
            return today
        
        if '昨天' in text or '昨日' in text:
            return today - timedelta(days=1)
        
        days_ago_match = re.search(r'(\d+)天前', text)
        if days_ago_match:
            days = int(days_ago_match.group(1))
            if days <= 1:
                return today - timedelta(days=days)
            return None
        
        date_patterns = [
            (r'(\d{4})年(\d{1,2})月(\d{1,2})日', '%Y年%m月%d日'),
            (r'(\d{4})-(\d{1,2})-(\d{1,2})', '%Y-%m-%d'),
            (r'(\d{4})/(\d{1,2})/(\d{1,2})', '%Y/%m/%d'),
        ]
        
        for pattern, _ in date_patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    year = int(match.group(1))
                    month = int(match.group(2))
                    day = int(match.group(3))
                    return date(year, month, day)
                except ValueError:
                    continue
        
        month_day_patterns = [
            r'(\d{1,2})月(\d{1,2})日',
            r'(\d{1,2})/(\d{1,2})',
        ]
        
        for pattern in month_day_patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    month = int(match.group(1))
                    day = int(match.group(2))
                    parsed = date(today.year, month, day)
                    if parsed > today:
                        parsed = date(today.year - 1, month, day)
                    return parsed
                except ValueError:
                    continue
        
        return None
    
    def _is_within_date_range(self, news_date: Optional[date]) -> bool:
        """检查日期是否在今天或昨天
        
        Args:
            news_date: 新闻日期，None表示无法解析
            
        Returns:
            True 如果日期是今天或昨天，False 否则
        """
        if news_date is None:
            return False
        
        today = datetime.now().date()
        yesterday = today - timedelta(days=1)
        
        return news_date in (today, yesterday)
    
    def _filter_news_by_date(self, title: str, content: str) -> bool:
        """严格过滤新闻日期，只保留今天或昨天的新闻
        
        Args:
            title: 新闻标题
            content: 新闻内容
            
        Returns:
            True 如果新闻是今天或昨天的，False 否则
        """
        text = f"{title} {content}"
        
        news_date = self._parse_date_from_text(text)
        
        if self._is_within_date_range(news_date):
            return True
        
        today = datetime.now().date()
        yesterday = today - timedelta(days=1)
        
        old_year_patterns = []
        for year in range(2020, today.year):
            old_year_patterns.append(f'{year}年')
            old_year_patterns.append(f'{year}/')
            old_year_patterns.append(f'{year}-')
        
        for pattern in old_year_patterns:
            if pattern in text:
                return False
        
        relative_patterns = [
            r'\d+小时前',
            r'\d+分钟前',
            r'刚刚',
        ]
        
        for pattern in relative_patterns:
            if re.search(pattern, text):
                return True
        
        return False
    
    def _compute_similarity(self, text1: str, text2: str) -> float:
        """计算文本相似度"""
        t1 = set(self._normalize_text(text1))
        t2 = set(self._normalize_text(text2))
        if not t1 or not t2:
            return 0.0
        return len(t1 & t2) / max(len(t1), len(t2))
    
    def _is_duplicate(self, title: str, url: str) -> bool:
        """检查是否重复"""
        norm_title = self._normalize_text(title)
        for seen in self._seen_titles:
            if self._compute_similarity(norm_title, seen) > 0.8:
                return True
        if url in self._seen_urls:
            return True
        return False
    
    def _add_to_seen(self, title: str, url: str):
        """添加到已见集合"""
        self._seen_titles.add(self._normalize_text(title))
        self._seen_urls.add(url)
    
    def _extract_source_from_url(self, url: str) -> str:
        """从URL中提取来源名称"""
        if not url:
            return "未知来源"
        
        try:
            from urllib.parse import urlparse
            
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            
            domain_mapping = {
                "zhuanlan.zhihu.com": "知乎",
                "www.zhihu.com": "知乎",
                "ithome.com": "IT之家",
                "www.ithome.com": "IT之家",
                "blog.csdn.net": "CSDN",
                "www.techwalker.com": "科技日报",
                "hub.baai.ac.cn": "新智元",
                "openai.com": "OpenAI官网",
                "anthropic.com": "Anthropic官网",
                "deepmind.google": "DeepMind",
                "blog.google": "Google官方博客",
                "www.technologyreview.com": "MIT Technology Review",
                "medium.com": "Medium",
                "arxiv.org": "arXiv",
                "finance.sina.com.cn": "新浪财经",
                "finance.sina.cn": "新浪财经",
                "news.pedaily.cn": "投资界",
                "abmedia.io": "ABMedia",
                "api-docs.deepseek.com": "DeepSeek官方文档",
                "www.scholat.com": "学者网",
                "m.sohu.com": "搜狐",
                "cdn.itjuzi.com": "IT桔子",
                "intuitionlabs.ai": "IntuitionLabs",
                "www.gartner.com": "Gartner",
                "www.ironhack.com": "Ironhack",
                "bigmodel.cn": "智谱AI官方文档",
                "docs.bigmodel.cn": "智谱AI官方文档",
                "www.bigmodel.cn": "智谱AI官网",
                "zhipuai.cn": "智谱AI官网",
                "www.zhipuai.cn": "智谱AI官网",
                "developer.aliyun.com": "阿里云开发者社区",
                "open.oceanbase.com": "OceanBase",
            }
            
            for domain_key, source_name in domain_mapping.items():
                if domain_key in domain:
                    return source_name
            
            domain_parts = domain.replace("www.", "").split(".")
            if domain_parts:
                return domain_parts[0].capitalize()
            
            return "未知来源"
            
        except Exception:
            return "未知来源"
    
    def _clean_content(self, content: str) -> str:
        """清理内容，移除HTML标签和混乱的文本"""
        if not content:
            return ""
        
        content = re.sub(r'<[^>]+>', '', content)
        content = re.sub(r'\[.*?\]', '', content)
        content = re.sub(r'!\[.*?\]\(.*?\)', '', content)
        content = re.sub(r'https?://\S+', '', content)
        content = re.sub(r'\s+', ' ', content)
        content = content.strip()
        
        return content
    
    def _is_recent_news(self, title: str, content: str) -> bool:
        """检查新闻是否为最近的内容（只保留今天或昨天的新闻）
        
        使用新的日期解析和过滤逻辑
        """
        return self._filter_news_by_date(title, content)
    
    def _classify_news(self, title: str, content: str) -> str:
        """分类新闻"""
        text = f"{title} {content}"
        scores = {}
        for category, keywords in self.CATEGORIES.items():
            score = sum(1 for kw in keywords if kw.lower() in text.lower())
            if score > 0:
                scores[category] = score
        
        if scores:
            return max(scores.items(), key=lambda x: x[1])[0]
        return "综合"
    
    def _extract_entities(self, text: str) -> List[str]:
        """提取关键实体，如果没有匹配到预定义实体，则从文本中提取关键词"""
        found = []
        text_lower = text.lower()
        for entity in self.IMPORTANT_ENTITIES:
            if entity.lower() in text_lower:
                found.append(entity)
        
        if found:
            return found[:5]
        
        keywords_patterns = [
            r'(?:GPT-?\d+(?:\.\d+)?)',
            r'(?:Claude\s*\d+(?:\.\d+)?)',
            r'(?:Gemini\s*\d+(?:\.\d+)?)',
            r'(?:DeepSeek\s*\w*)',
            r'(?:Qwen[\w-]*)',
            r'(?:Llama\s*\d*)',
            r'(?:ChatGPT)',
            r'(?:OpenAI)',
            r'(?:Anthropic)',
            r'(?:DeepMind)',
            r'(?:人工智能)',
            r'(?:机器学习)',
            r'(?:深度学习)',
            r'(?:大模型)',
            r'(?:多模态)',
            r'(?:智能体)',
            r'(?:Agent)',
            r'(?:RAG)',
            r'(?:LLM)',
            r'(?:NLP)',
            r'(?:AI)',
        ]
        
        extracted_keywords = []
        for pattern in keywords_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                keyword = match.strip()
                if keyword and keyword not in extracted_keywords:
                    extracted_keywords.append(keyword)
        
        if extracted_keywords:
            return extracted_keywords[:5]
        
        chinese_keywords = re.findall(r'[\u4e00-\u9fa5]{2,6}(?:AI|智能|模型|学习|技术|研究|应用)', text)
        for kw in chinese_keywords:
            if kw not in extracted_keywords and len(extracted_keywords) < 5:
                extracted_keywords.append(kw)
        
        return extracted_keywords[:5]
    
    def _calculate_importance(self, title: str, content: str, category: str) -> float:
        """计算新闻重要性分数"""
        score = 0.5
        
        importance_keywords = [
            ("突破", 0.15), ("发布", 0.1), ("推出", 0.1), ("首次", 0.12),
            ("重大", 0.15), ("创新", 0.1), ("超越", 0.12), ("最新", 0.05),
            ("GPT-5", 0.2), ("Claude 4", 0.2), ("Gemini 2", 0.18),
            ("OpenAI", 0.1), ("Anthropic", 0.1), ("Google DeepMind", 0.1),
        ]
        
        text = f"{title} {content}".lower()
        for keyword, boost in importance_keywords:
            if keyword.lower() in text:
                score += boost
        
        category_boost = {
            "大模型": 0.1,
            "AI研究": 0.08,
            "AI应用": 0.05,
        }
        score += category_boost.get(category, 0)
        
        return min(score, 1.0)
    
    def _extract_keywords(self, news_list: List[NewsItem]) -> List[Tuple[str, int]]:
        """提取关键词"""
        all_text = " ".join([f"{item.title} {item.content}" for item in news_list])
        words = re.findall(r'[\u4e00-\u9fa5]{2,4}|[A-Z][a-z]+(?:[A-Z][a-z]+)*|\b[A-Z]{2,}\b', all_text)
        
        stop_words = set([
            "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着", "没有", "看", "好", "自己", "这",
            "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with", "by", "is", "are", "was", "were", "be", "been", "being"
        ])
        
        ai_keywords = set([
            "AI", "GPT", "LLM", "Claude", "Gemini", "DeepSeek", "Qwen",
            "OpenAI", "Anthropic", "Google", "Meta", "NVIDIA",
            "模型", "大模型", "人工智能", "机器学习", "深度学习",
        ])
        
        filtered_words = [w for w in words if len(w) >= 2 and w.lower() not in stop_words and w not in stop_words]
        word_counts = Counter(filtered_words)
        
        result = []
        for word, count in word_counts.most_common(20):
            if word in ai_keywords or count >= 2:
                result.append((word, count))
        
        return result[:15]
    
    def _generate_basic_insights(self, news_list: List[NewsItem]) -> List[str]:
        """生成基础洞察（无LLM时的后备方案）"""
        insights = []
        
        categories = Counter([item.category for item in news_list])
        
        if categories.get("大模型", 0) >= 2:
            insights.append("🤖 大模型领域持续活跃，技术迭代加速，建议关注新模型的能力边界和应用场景")
        
        if categories.get("AI研究", 0) >= 1:
            insights.append("🔬 AI研究有新突破，学术进展值得关注，可能带来技术范式转变")
        
        if categories.get("AI应用", 0) >= 2:
            insights.append("💼 AI应用落地加速，产品创新活跃，可探索业务结合机会")
        
        if categories.get("AI伦理", 0) >= 1:
            insights.append("⚠️ AI监管政策动态需关注，及时评估合规风险和影响")
        
        if not insights:
            insights.append("📈 AI领域今日整体平稳，持续关注技术演进和行业动态")
        
        return insights
    
    def _generate_basic_recommendations(self, trend_analysis: TrendAnalysis) -> List[str]:
        """生成基础建议"""
        recommendations = []
        
        if trend_analysis.categories.get("大模型", 0) >= 2:
            recommendations.append("🔍 评估新模型能力边界，更新技术选型参考")
        
        if trend_analysis.categories.get("AI应用", 0) >= 1:
            recommendations.append("💡 关注新AI产品功能，寻找业务结合点")
        
        if trend_analysis.categories.get("AI研究", 0) >= 1:
            recommendations.append("📚 追踪最新研究论文，保持技术敏感度")
        
        recommendations.append("📋 建立AI资讯监测机制，及时捕捉重要信号")
        
        return recommendations[:4]
    
    def _generate_basic_summary(self, news: list, topics: list, trend: TrendAnalysis) -> str:
        """生成基础摘要"""
        if not news and not topics:
            return "今日暂无重要AI资讯，市场整体平静。"
        
        parts = []
        
        if news:
            parts.append(f"今日AI领域共{len(news)}条重要资讯")
        
        if trend.categories:
            cats = list(trend.categories.keys())
            if len(cats) <= 3:
                parts.append(f"涵盖{', '.join(cats)}等领域")
            else:
                parts.append(f"涵盖{', '.join(cats[:3])}等{len(cats)}个领域")
        
        if trend.keywords:
            top_kw = [k for k, v in trend.keywords[:3]]
            parts.append(f"核心热词：{'、'.join(top_kw)}")
        
        return "，".join(parts) + "。" if parts else "今日AI领域动态丰富，建议深入了解。"
    
    async def _llm_enhanced_analysis(self, news_list: List[NewsItem]) -> Dict[str, Any]:
        """使用LLM进行增强分析"""
        if not self.llm_gateway or not news_list:
            return {
                "summaries": {},
                "key_insights": [],
                "emerging_topics": [],
                "market_signals": [],
                "deep_insights": [],
                "recommendations": [],
                "highlight": None,
                "summary": ""
            }
        
        try:
            log_info("DailyReportService", "Starting LLM enhanced analysis...")
            
            news_text = "\n".join([
                f"【{i+1}】{item.title}\n   {item.content[:150]}..."
                for i, item in enumerate(news_list[:8])
            ])
            
            prompt = f"""你是一个专业的AI行业分析师。请基于以下今日AI新闻，进行深度分析：

{news_text}

请以JSON格式返回分析结果，格式如下：
{{
    "key_insights": ["洞察1", "洞察2", "洞察3"],
    "emerging_topics": ["新兴话题1", "新兴话题2"],
    "market_signals": ["市场信号1", "市场信号2"],
    "deep_insights": ["深度洞察1", "深度洞察2", "深度洞察3"],
    "recommendations_investor": ["投资者建议1", "投资者建议2"],
    "recommendations_enterprise": ["企业用户建议1", "企业用户建议2"],
    "recommendations_developer": ["开发者建议1", "开发者建议2"],
    "recommendations_policy": ["政策制定者建议1", "政策制定者建议2"],
    "highlight": "最值得关注的新闻标题",
    "highlight_analysis": "焦点新闻的详细分析（100-150字）"
}}

要求：
1. key_insights: 3-5条关键趋势洞察
2. emerging_topics: 2-3个新兴话题
3. market_signals: 2-3个市场信号
4. deep_insights: 3-5条深度行业洞察
5. recommendations_investor: 2-3条针对投资者的建议
6. recommendations_enterprise: 2-3条针对企业用户的建议
7. recommendations_developer: 2-3条针对开发者的建议
8. recommendations_policy: 2-3条针对政策制定者的建议
9. highlight: 选出最值得关注的一条新闻标题
10. highlight_analysis: 对焦点新闻的详细分析

只返回JSON，不要其他文字。"""

            from ..llm.types import Message
            
            messages = [
                Message(role="system", content="你是一个专业的AI行业分析师，擅长从新闻中提取洞察和趋势。"),
                Message(role="user", content=prompt)
            ]
            
            response = await self.llm_gateway.chat(messages, temperature=0.7)
            content = response.content or ""
            
            log_info("DailyReportService", f"LLM response length: {len(content)}")
            
            try:
                json_match = re.search(r'\{[\s\S]*\}', content)
                if json_match:
                    json_str = json_match.group(0)
                    log_info("DailyReportService", f"Extracted JSON length: {len(json_str)}")
                    
                    result = json.loads(json_str)
                    log_info("DailyReportService", "LLM analysis completed successfully")
                    return {
                        "summaries": {},
                        "key_insights": result.get("key_insights", []),
                        "emerging_topics": result.get("emerging_topics", []),
                        "market_signals": result.get("market_signals", []),
                        "deep_insights": result.get("deep_insights", []),
                        "recommendations_investor": result.get("recommendations_investor", []),
                        "recommendations_enterprise": result.get("recommendations_enterprise", []),
                        "recommendations_developer": result.get("recommendations_developer", []),
                        "recommendations_policy": result.get("recommendations_policy", []),
                        "highlight": result.get("highlight"),
                        "highlight_analysis": result.get("highlight_analysis", "")
                    }
                else:
                    log_error("DailyReportService", "No JSON found in LLM response")
                    log_error("DailyReportService", f"Response preview: {content[:500]}")
            except (json.JSONDecodeError, IndexError) as e:
                log_error("DailyReportService", f"Failed to parse LLM response: {e}")
                log_error("DailyReportService", f"JSON string preview: {json_str[:500] if json_match else 'N/A'}")
            
        except Exception as e:
            log_error("DailyReportService", f"LLM analysis failed: {e}")
        
        return {
            "summaries": {},
            "key_insights": [],
            "emerging_topics": [],
            "market_signals": [],
            "deep_insights": [],
            "recommendations": [],
            "highlight": None,
            "summary": ""
        }
    
    async def _fetch_news_batch(self, query_name: str, query: str, max_results: int = 5) -> List[Dict]:
        """批量获取新闻"""
        try:
            result = await self.tavily_tool.execute(
                query=query,
                max_results=max_results
            )
            
            if result.success and result.data:
                return result.data.get("results", [])
        except Exception as e:
            log_error("DailyReportService", f"Fetch news failed for {query_name}: {e}")
        
        return []
    
    async def generate_report(
        self, 
        use_llm: bool = True,
        progress_callback: Optional[Callable[[str], Awaitable[None]]] = None,
        force_regenerate: bool = False
    ) -> DailyReport:
        """生成日报报告
        
        Args:
            use_llm: 是否使用LLM增强分析（默认启用）
            progress_callback: 进度回调函数，用于发送进度提示
            force_regenerate: 是否强制重新生成（忽略日期检查）
        """
        today = datetime.now().strftime("%Y-%m-%d")
        
        if not force_regenerate and self._last_report_date == today and self._last_report:
            log_info("DailyReportService", f"Report already generated for today, returning cached report", {"date": today})
            return self._last_report
        
        log_info("DailyReportService", f"Generating daily report v4.1 (LLM: {use_llm})")
        
        if progress_callback:
            await progress_callback("📰 正在获取今日AI资讯...")
        
        self._seen_titles.clear()
        self._seen_urls.clear()
        
        all_news_raw = []
        
        fetch_tasks = [
            self._fetch_news_batch(name, query, 5)
            for name, query in self.SEARCH_QUERIES
        ]
        
        news_results = await asyncio.gather(*fetch_tasks)
        
        for results in news_results:
            all_news_raw.extend(results)
        
        if progress_callback:
            await progress_callback("📊 正在处理和分析资讯...")
        
        ai_news = []
        for item in all_news_raw:
            title = item.get("title", "")
            url = item.get("url", "")
            content = item.get("content", "")
            
            if not title or self._is_duplicate(title, url):
                continue
            
            if not self._is_recent_news(title, content):
                continue
            
            self._add_to_seen(title, url)
            
            source = item.get("source", "") or self._extract_source_from_url(url)
            
            cleaned_content = self._clean_content(content)
            
            category = self._classify_news(title, content)
            importance = self._calculate_importance(title, content, category)
            entities = self._extract_entities(f"{title} {content}")
            
            news_item = NewsItem(
                title=title,
                url=url,
                content=cleaned_content,
                category=category,
                importance_score=importance,
                source=source,
                related_entities=entities
            )
            
            ai_news.append(news_item)
        
        ai_news.sort(key=lambda x: x.importance_score, reverse=True)
        ai_news = ai_news[:12]
        
        llm_analysis = {
            "summaries": {},
            "key_insights": [],
            "emerging_topics": [],
            "market_signals": [],
            "deep_insights": [],
            "recommendations_investor": [],
            "recommendations_enterprise": [],
            "recommendations_developer": [],
            "recommendations_policy": [],
            "highlight": None,
            "highlight_analysis": ""
        }
        
        if use_llm and self.llm_gateway:
            if progress_callback:
                await progress_callback("🧠 正在使用AI进行深度分析...")
            llm_analysis = await self._llm_enhanced_analysis(ai_news)
        
        if progress_callback:
            await progress_callback("🌐 正在获取热点话题...")
        
        hot_result = await self.tavily_tool.execute(
            query="AI artificial intelligence trending breakthrough research 2024 2025",
            max_results=6
        )
        
        hot_topics = []
        if hot_result.success and hot_result.data:
            for item in hot_result.data.get("results", [])[:6]:
                url = item.get("url", "")
                source = item.get("source", "") or self._extract_source_from_url(url)
                content = item.get("content", "")
                cleaned_content = self._clean_content(content)
                
                hot_topics.append({
                    "title": item.get("title", ""),
                    "summary": cleaned_content[:150] if cleaned_content else "",
                    "source": source,
                    "url": url
                })
        
        keywords = self._extract_keywords(ai_news)
        categories = Counter([item.category for item in ai_news])
        
        key_insights = llm_analysis.get("key_insights", [])
        if not key_insights and categories:
            key_insights = [f"今日热点领域：{max(categories.items(), key=lambda x: x[1])[0]}"]
        
        trend_analysis = TrendAnalysis(
            keywords=keywords,
            categories=dict(categories),
            sentiment="积极" if len(ai_news) >= 5 else "平稳",
            key_insights=key_insights,
            emerging_topics=llm_analysis.get("emerging_topics", []),
            market_signals=llm_analysis.get("market_signals", [])
        )
        
        deep_insights = llm_analysis.get("deep_insights", [])
        if not deep_insights:
            deep_insights = self._generate_basic_insights(ai_news)
        
        recommendations_investor = llm_analysis.get("recommendations_investor", [])
        recommendations_enterprise = llm_analysis.get("recommendations_enterprise", [])
        recommendations_developer = llm_analysis.get("recommendations_developer", [])
        recommendations_policy = llm_analysis.get("recommendations_policy", [])
        
        if not recommendations_investor and not recommendations_enterprise:
            basic_recs = self._generate_basic_recommendations(trend_analysis)
            recommendations_investor = basic_recs[:2] if len(basic_recs) > 0 else []
            recommendations_enterprise = basic_recs[2:4] if len(basic_recs) > 2 else []
            recommendations_developer = basic_recs[4:6] if len(basic_recs) > 4 else []
            recommendations_policy = basic_recs[6:8] if len(basic_recs) > 6 else []
        
        highlight_story = llm_analysis.get("highlight")
        highlight_analysis = llm_analysis.get("highlight_analysis", "")
        
        statistics = {
            "total_news": len(ai_news),
            "total_topics": len(hot_topics),
            "categories": dict(categories),
            "top_category": max(categories.items(), key=lambda x: x[1])[0] if categories else "N/A",
            "avg_importance": round(sum(n.importance_score for n in ai_news) / len(ai_news), 2) if ai_news else 0,
            "entities_found": len(set(e for n in ai_news for e in n.related_entities)),
        }
        
        if progress_callback:
            await progress_callback("✅ 日报生成完成！")
        
        log_info("DailyReportService", "Report generated successfully", {"enhanced": use_llm})
        
        report = DailyReport(
            date=datetime.now().strftime("%Y年%m月%d日"),
            title="AI每日日报",
            ai_news=ai_news,
            hot_topics=hot_topics,
            trend_analysis=trend_analysis,
            summary="",
            deep_insights=deep_insights,
            recommendations=[],
            statistics=statistics,
            tips="",
            highlight_story=highlight_story,
            highlight_analysis=highlight_analysis,
            recommendations_investor=recommendations_investor,
            recommendations_enterprise=recommendations_enterprise,
            recommendations_developer=recommendations_developer,
            recommendations_policy=recommendations_policy,
            is_enhanced=use_llm
        )
        
        self._last_report_date = today
        self._last_report = report
        
        return report
    
    async def _generate_tips(self) -> str:
        """生成每日Tips，基于日期的动态更新机制，避免重复"""
        from datetime import datetime
        tips_list = [
            "💡 每天深入理解一个AI概念，构建完整知识体系。",
            "🚀 AI技术迭代迅速，保持学习节奏是关键。",
            "📊 数据驱动决策，用分析替代直觉判断。",
            "🎯 明确应用场景，技术选型才能有的放矢。",
            "🌟 保持技术好奇心，创新源于持续探索。",
            "⚡ 快速验证原型，小步快跑迭代优化。",
            "🔗 跨领域融合，AI+X创造无限可能。",
            "🛡️ 重视AI安全，发展与治理并重。",
            "📚 阅读论文是了解前沿技术的最佳途径。",
            "🎨 多模态AI将成为未来的主流方向。",
            "⚖️ 平衡模型能力与资源消耗是工程实践。",
            "🔍 深入理解AI原理比只会调用API更重要。",
            "🧩 模块化设计让AI应用更易维护和扩展。",
            "🎯 关注用户体验是AI产品成功的关键。",
            "📈 持续监控AI模型性能是必要的运维实践。",
            "🤝 开放生态与AI伦理是行业健康发展的基石。",
            "💻 代码质量决定了AI系统的可靠性。",
            "🧠 理解业务需求才能设计出真正有用的AI。",
            "🔄 持续学习是AI从业者的必备素养。",
            "🎨 创意与技术结合产生AI应用的差异化优势。",
            "📊 数据质量是AI模型成功的基础。",
            "⚙️ 工程化能力决定AI项目的落地效率。",
            "🎯 聚焦核心能力比追求全面更重要。",
            "🔬 理论与实践结合是AI学习的最佳方式。",
            "🔍 关注AI安全是AI应用不可或缺的一环。",
            "🎯 用户需求是AI产品设计的出发点。",
            "📈 持续迭代是AI产品优化的有效方法。",
            "💡 创新思维是AI技术突破的源泉。",
            "🚀 持续学习是跟上AI技术发展的必要条件。",
            "🎯 明确目标是AI项目成功的关键。",
            "🔄 快速反馈循环是AI产品优化的有效方法。",
        ]
        
        today = datetime.now()
        day_of_year = today.timetuple().tm_yday
        tip_index = day_of_year % len(tips_list)
        
        return tips_list[tip_index]
    
    def _create_progress_bar(self, value: int, max_val: int, width: int = 10) -> str:
        """创建进度条"""
        filled = int((value / max_val) * width) if max_val > 0 else 0
        return "█" * filled + "░" * (width - filled)
    
    def _format_ascii_chart(self, data: Dict[str, int], max_width: int = 12) -> str:
        """创建ASCII图表"""
        if not data:
            return "暂无数据"
        
        lines = []
        max_val = max(data.values()) if data else 1
        
        for category, count in sorted(data.items(), key=lambda x: x[1], reverse=True)[:5]:
            bar = self._create_progress_bar(count, max_val, max_width)
            lines.append(f"  {category:<6} {bar} {count}条")
        
        return "\n".join(lines)
    
    def format_report(self, report: DailyReport) -> str:
        lines = [
            f"📰 {report.title}",
            f"📅 {report.date}",
            f"{'🧠 AI增强版' if report.is_enhanced else '⚡ 快速版'}",
            "",
            "════════════════════════════════════",
            "",
        ]
        
        lines.extend([
            "📊 今日数据概览",
            "",
            f"  📰 资讯总数：{report.statistics['total_news']}条",
            f"  🔥 热点话题：{report.statistics['total_topics']}个",
            f"  📈 热门领域：{report.statistics['top_category']}",
            f"  ⭐ 平均重要性：{report.statistics['avg_importance']:.1f}/1.0",
            "",
        ])
        
        if report.statistics['categories']:
            lines.extend([
                "📈 领域分布",
                self._format_ascii_chart(report.statistics['categories']),
                "",
            ])
        
        lines.extend([
            "────────────────────────────────",
            "",
            "🔥 精选AI资讯（按重要性排序）",
            "",
        ])
        
        for i, item in enumerate(report.ai_news[:6], 1):
            priority = "⭐" if item.importance_score >= 0.7 else "◎"
            lines.append(f"{priority} {i}. {item.title}")
            lines.append(f"   【{item.category}】{' '.join(['#'+e for e in item.related_entities[:3]])}")
            
            display_content = item.summary if item.summary else item.content
            if display_content:
                content = display_content[:160] + "..." if len(display_content) > 160 else display_content
                lines.append(f"   {content}")
            if item.url:
                short_url = item.url[:55] + "..." if len(item.url) > 55 else item.url
                lines.append(f"   🔗 {short_url}")
            lines.append("")
        
        if report.highlight_story:
            lines.extend([
                "🌟 今日焦点",
                "",
                f"  {report.highlight_story}",
                "",
            ])
        
        if report.hot_topics:
            lines.extend([
                "────────────────────────────────",
                "",
                "🌐 前沿热点话题",
                "",
            ])
            
            for i, item in enumerate(report.hot_topics[:4], 1):
                lines.append(f"💬 {i}. {item['title']}")
                if item.get('summary'):
                    lines.append(f"   {item['summary']}...")
                lines.append("")
        
        lines.extend([
            "────────────────────────────────",
            "",
            "🎯 趋势分析与洞察",
            "",
        ])
        
        for insight in report.trend_analysis.key_insights[:3]:
            lines.append(f"  ▸ {insight}")
        
        if report.trend_analysis.keywords:
            lines.append("")
            lines.append("  🔖 热词云：")
            kw_line = "  " + "  ".join([f"#{k}" for k, v in report.trend_analysis.keywords[:8]])
            lines.append(kw_line)
        
        if report.trend_analysis.emerging_topics:
            lines.append("")
            lines.append("  🌱 新兴话题：")
            for topic in report.trend_analysis.emerging_topics:
                lines.append(f"    • {topic}")
        
        if report.trend_analysis.market_signals:
            lines.append("")
            lines.append("  📊 市场信号：")
            for signal in report.trend_analysis.market_signals:
                lines.append(f"    • {signal}")
        
        lines.extend([
            "",
            "────────────────────────────────",
            "",
            "💡 深度洞察",
            "",
        ])
        
        for i, insight in enumerate(report.deep_insights, 1):
            lines.append(f"  {insight}")
        
        lines.extend([
            "",
            "────────────────────────────────",
            "",
            "📋 行动建议",
            "",
        ])
        
        for i, rec in enumerate(report.recommendations, 1):
            lines.append(f"  {rec}")
        
        lines.extend([
            "",
            "────────────────────────────────",
            "",
            f"📝 今日摘要：{report.summary}",
            "",
            f"{report.tips}",
            "",
            "════════════════════════════════════",
            "",
            "🤖 ClawChat AI助手 为您服务",
            "💡 发送 /日报 获取今日AI日报",
        ])
        
        return "\n".join(lines)
    
    def _create_progress_bars(self, categories: Dict[str, int], max_width: int = 12) -> Dict[str, str]:
        """为每个分类创建进度条可视化"""
        progress_bars = {}
        if not categories:
            return progress_bars
        
        max_val = max(categories.values()) if categories else 1
        
        for category, count in categories.items():
            filled = int((count / max_val) * max_width) if max_val > 0 else 0
            progress_bars[category] = "█" * filled + "░" * (max_width - filled)
        
        return progress_bars
    
    def _get_market_signal_interpretations(self, signals: List[str]) -> List[str]:
        """为市场信号提供解读"""
        interpretations = []
        base_interpretations = [
            "这是一个重要的市场动态信号，建议密切关注",
            "该信号可能预示着行业格局的变化",
            "建议结合更多数据进行深入分析",
            "这对相关企业可能产生深远影响",
            "需要持续跟踪后续发展"
        ]
        
        for i in range(len(signals)):
            interpretations.append(base_interpretations[i % len(base_interpretations)])
        
        return interpretations
    
    def render_report_with_template(self, report: DailyReport, template_path: str = "AI日报.md") -> str:
        """使用模板渲染日报
        
        Args:
            report: 日报数据对象
            template_path: 模板文件路径
            
        Returns:
            渲染后的Markdown内容
        """
        from pathlib import Path
        
        try:
            template_file = Path(template_path)
            if not template_file.exists():
                log_error("DailyReportService", f"Template file not found: {template_path}")
                return self.format_report(report)
            
            template = template_file.read_text(encoding='utf-8')
            
            categories = report.statistics.get('categories', {})
            progress_bars = self._create_progress_bars(categories)
            market_signal_interpretations = self._get_market_signal_interpretations(
                report.trend_analysis.market_signals
            )
            
            from jinja2 import Template
            
            jinja_template = Template(template)
            
            rendered = jinja_template.render(
                date=report.date,
                total_news=report.statistics['total_news'],
                total_topics=report.statistics['total_topics'],
                top_category=report.statistics['top_category'],
                avg_importance=report.statistics['avg_importance'],
                categories=categories,
                progress_bars=progress_bars,
                ai_news=report.ai_news,
                highlight_story=report.highlight_story,
                highlight_analysis=report.highlight_analysis,
                hot_topics=report.hot_topics,
                trend_analysis=report.trend_analysis,
                market_signal_interpretations=market_signal_interpretations,
                deep_insights=report.deep_insights,
                recommendations_investor=report.recommendations_investor,
                recommendations_enterprise=report.recommendations_enterprise,
                recommendations_developer=report.recommendations_developer,
                recommendations_policy=report.recommendations_policy,
                summary=report.summary,
                tips=report.tips
            )
            
            log_info("DailyReportService", "Report rendered with template successfully")
            return rendered
            
        except Exception as e:
            log_error("DailyReportService", f"Failed to render with template: {e}")
            return self.format_report(report)
    
    def save_report_to_file(self, report: DailyReport, output_dir: str = ".", template_path: str = "AI日报.md") -> str:
        """保存日报到文件
        
        Args:
            report: 日报数据对象
            output_dir: 输出目录
            template_path: 模板文件路径
            
        Returns:
            保存的文件路径
        """
        from pathlib import Path
        from datetime import datetime
        
        try:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            
            date_str = datetime.now().strftime("%Y-%m-%d")
            filename = f"AI日报_{date_str}.md"
            file_path = output_path / filename
            
            content = self.render_report_with_template(report, template_path)
            
            file_path.write_text(content, encoding='utf-8')
            
            log_info("DailyReportService", f"Report saved to {file_path}")
            return str(file_path)
            
        except Exception as e:
            log_error("DailyReportService", f"Failed to save report to file: {e}")
            raise
    
    async def upload_report_to_feishu(
        self, 
        report: DailyReport, 
        folder_path: str = "我的文件夹/AI日报",
        template_path: str = "AI日报.md",
        permission_user_id: str = ""
    ) -> Optional[str]:
        """上传日报到飞书云盘
        
        Args:
            report: 日报数据对象
            folder_path: 飞书云盘中的目标文件夹路径，如 "我的文件夹/AI日报"
            template_path: 模板文件路径
            permission_user_id: 需要授权的用户ID (openid)
            
        Returns:
            上传成功返回文件token，失败返回None
        """
        if not self._feishu_drive:
            log_error("DailyReportService", "Feishu drive service not initialized")
            return None
        
        try:
            content = self.render_report_with_template(report, template_path)
            
            date_str = datetime.now().strftime("%Y-%m-%d")
            file_name = f"AI日报_{date_str}.md"
            
            file_token = await self._feishu_drive.upload_to_folder_path(
                content=content,
                file_name=file_name,
                folder_path=folder_path,
                permission_user_id=permission_user_id
            )
            
            if file_token:
                log_info("DailyReportService", f"Report uploaded to Feishu drive", {
                    "file_name": file_name,
                    "folder_path": folder_path,
                    "file_token": file_token
                })
            else:
                log_error("DailyReportService", "Failed to upload report to Feishu drive")
            
            return file_token
            
        except Exception as e:
            log_error("DailyReportService", f"Failed to upload report to Feishu: {e}")
            return None
    
    async def upload_report_to_dingtalk(
        self,
        report: DailyReport,
        union_id: str,
        template_path: str = "AI日报.md",
        folder_name: str = "AI日报"
    ) -> Dict[str, Any]:
        """上传日报到钉钉云盘
        
        Args:
            report: 日报数据对象
            union_id: 用户 unionId
            template_path: 模板文件路径
            folder_name: 钉盘文件夹名称
            
        Returns:
            {
                "success": bool,
                "file_id": str,
                "file_name": str,
                "share_url": str,
                "error": str (if failed)
            }
        """
        if not self._dingtalk_drive:
            log_error("DailyReportService", "Dingtalk drive service not initialized")
            return {"success": False, "error": "钉钉云盘服务未初始化"}
        
        try:
            content = self.render_report_with_template(report, template_path)
            
            date_str = datetime.now().strftime("%Y-%m-%d")
            file_name = f"AI日报_{date_str}.md"
            
            result = await self._dingtalk_drive.upload_to_my_files(
                content=content,
                file_name=file_name,
                union_id=union_id,
                folder_name=folder_name
            )
            
            if result.get("success"):
                log_info("DailyReportService", "Report uploaded to Dingtalk drive", {
                    "file_name": file_name,
                    "folder_name": folder_name,
                    "file_id": result.get("file_id"),
                    "share_url": result.get("share_url", "")[:50]
                })
            else:
                log_error("DailyReportService", "Failed to upload report to Dingtalk drive", {
                    "error": result.get("error")
                })
            
            return result
            
        except Exception as e:
            log_error("DailyReportService", f"Failed to upload report to Dingtalk: {e}")
            return {"success": False, "error": str(e)}
    
    async def generate_and_upload_report(
        self,
        use_llm: bool = True,
        output_dir: str = ".",
        template_path: str = "AI日报.md",
        feishu_folder_path: str = "我的文件夹/AI日报",
        upload_to_feishu: bool = True,
        permission_user_id: str = "",
        progress_callback: Optional[Callable[[str], Awaitable[None]]] = None,
        force_regenerate: bool = False
    ) -> Tuple[DailyReport, Optional[str], Optional[str]]:
        """生成日报并上传到飞书云盘
        
        Args:
            use_llm: 是否使用LLM增强分析
            output_dir: 本地输出目录
            template_path: 模板文件路径
            feishu_folder_path: 飞书云盘目标文件夹路径
            upload_to_feishu: 是否上传到飞书云盘
            permission_user_id: 需要授权的用户ID (openid)
            progress_callback: 进度回调函数
            force_regenerate: 是否强制重新生成（忽略日期检查）
            
        Returns:
            (日报对象, 本地文件路径, 飞书文件token)
        """
        today = datetime.now().strftime("%Y-%m-%d")
        
        if not force_regenerate and self._last_report_date == today and self._last_report:
            log_info("DailyReportService", f"Report already generated for today, skipping save and upload", {"date": today})
            return self._last_report, None, None
        
        report = await self.generate_report(use_llm=use_llm, progress_callback=progress_callback, force_regenerate=force_regenerate)
        
        local_file_path = None
        feishu_file_token = None
        
        try:
            local_file_path = self.save_report_to_file(report, output_dir, template_path)
        except Exception as e:
            log_error("DailyReportService", f"Failed to save report locally: {e}")
        
        if upload_to_feishu and self._feishu_drive:
            if progress_callback:
                await progress_callback("☁️ 正在上传日报到飞书云盘...")
            feishu_file_token = await self.upload_report_to_feishu(
                report, 
                folder_path=feishu_folder_path,
                template_path=template_path,
                permission_user_id=permission_user_id
            )
        
        return report, local_file_path, feishu_file_token
    
    async def upload_report_by_platform(
        self,
        report: DailyReport,
        platform: str,
        user_id: str,
        template_path: str = "AI日报.md"
    ) -> Dict[str, Any]:
        """根据平台上传日报
        
        Args:
            report: 日报数据对象
            platform: 平台名称 ('feishu' 或 'dingtalk')
            user_id: 用户ID (飞书 openid 或 钉钉 unionId)
            template_path: 模板文件路径
            
        Returns:
            {
                "success": bool,
                "platform": str,
                "file_id": str,
                "file_name": str,
                "share_url": str,
                "error": str (if failed)
            }
        """
        if platform == 'feishu':
            file_token = await self.upload_report_to_feishu(
                report,
                folder_path="我的文件夹/AI日报",
                template_path=template_path,
                permission_user_id=user_id
            )
            if file_token:
                return {
                    "success": True,
                    "platform": "feishu",
                    "file_id": file_token,
                    "file_name": f"AI日报_{datetime.now().strftime('%Y-%m-%d')}.md",
                    "share_url": f"https://feishu.cn/file/{file_token}"
                }
            else:
                return {"success": False, "platform": "feishu", "error": "上传到飞书云盘失败"}
        
        elif platform == 'dingtalk':
            result = await self.upload_report_to_dingtalk(
                report,
                union_id=user_id,
                template_path=template_path,
                folder_name="AI日报"
            )
            result["platform"] = "dingtalk"
            return result
        
        else:
            return {"success": False, "platform": platform, "error": f"不支持的平台: {platform}"}


__all__ = ["DailyReportService", "DailyReport"]
