import json
from typing import Any, Dict, Optional, List
from ..llm import LLMClient
from ..tools import ToolRegistry
from .prompt import build_prompt, strip_markdown
from ..utils import log_info, log_error
from ..services.amap import AmapClient
from ..services.internet_cafe import InternetCafeService
from ..services.movie import MovieService
from ..services.spa import SpaRecommendationService


class AgentRunner:
    def __init__(
        self,
        llm: LLMClient,
        tools: ToolRegistry,
        max_steps: int = 10
    ):
        self.llm = llm
        self.tools = tools
        self.max_steps = max_steps
        self.user_location: Optional[str] = None
        self.conversation_history: Dict[str, List[dict]] = {}
        self.amap_client: Optional[AmapClient] = None
        self.internet_cafe_service: Optional[InternetCafeService] = None
        self.movie_service: Optional[MovieService] = None
        self.spa_service: Optional[SpaRecommendationService] = None
        self.selected_cinema: Dict[str, dict] = {}
    
    def set_amap_client(self, amap_client: AmapClient):
        self.amap_client = amap_client
        self.internet_cafe_service = InternetCafeService(amap_client)
        self.movie_service = MovieService()
        self.spa_service = SpaRecommendationService()
    
    def set_user_location(self, location: str):
        self.user_location = location
        log_info("Agent", "User location set", {"location": location})
    
    def _get_history(self, chat_id: str) -> List[dict]:
        return self.conversation_history.get(chat_id, [])
    
    def _add_to_history(self, chat_id: str, user_msg: str, assistant_msg: str):
        if chat_id not in self.conversation_history:
            self.conversation_history[chat_id] = []
        
        self.conversation_history[chat_id].append({
            "user": user_msg,
            "assistant": assistant_msg
        })
        
        if len(self.conversation_history[chat_id]) > 20:
            self.conversation_history[chat_id] = self.conversation_history[chat_id][-20:]
    
    async def run(self, message: str, context: list[str], chat_id: str = "default") -> str:
        log_info("Agent", "Processing message", {"message_length": len(message), "chat_id": chat_id})
        
        if message.startswith("/上网"):
            return await self._handle_internet_cafe_command(message, chat_id)
        
        if message.startswith("/吃饭") or message.startswith("/美食") or message.startswith("/餐厅"):
            return await self._handle_restaurant_command(message, chat_id)
        
        if message.startswith("/娱乐"):
            return await self._handle_entertainment_command(message, chat_id)
        
        if message.startswith("/选择娱乐"):
            return await self._handle_entertainment_selection(message, chat_id)
        
        if message.startswith("/电影"):
            return await self._handle_cinema_command(message, chat_id)
        
        if message.startswith("/排片"):
            return await self._handle_schedule_command(message, chat_id)
        
        if message.startswith("/热映"):
            return await self._handle_now_playing_command(message, chat_id)
        
        if message.startswith("/洗脚") or message.startswith("/足浴") or message.startswith("/按摩"):
            return await self._handle_spa_command(message, chat_id)
        
        if message.startswith("/设置位置"):
            return await self._handle_set_location(message, chat_id)
        
        enhanced_context = context.copy()
        if self.user_location:
            enhanced_context.append(f"用户当前位置坐标: {self.user_location}")
        
        history = self._get_history(chat_id)
        messages = build_prompt(message, enhanced_context, history)
        
        for step in range(self.max_steps):
            response = await self.llm.chat(messages)
            
            if response.get("tool_calls"):
                for tool_call in response["tool_calls"]:
                    result = await self._execute_tool(tool_call)
                    messages.append({
                        "role": "assistant",
                        "content": f"Tool result: {result}"
                    })
            else:
                content = response.get("content", "")
                content = strip_markdown(content)
                self._add_to_history(chat_id, message, content)
                log_info("Agent", "Response generated", {"response_length": len(content)})
                return content
        
        return "已达到最大调用次数"
    
    async def _handle_internet_cafe_command(self, message: str, chat_id: str) -> str:
        if not self.amap_client:
            return "高德地图服务未启用，请联系管理员配置API密钥。"
        
        if not self.user_location:
            return "请先设置您的位置。发送 /设置位置 您的地址 来设置位置。\n例如：/设置位置 北京市海淀区中关村"
        
        log_info("Agent", "Handling internet cafe command", {"location": self.user_location})
        
        try:
            recommendations = await self.internet_cafe_service.recommend(
                self.user_location, 
                radius=5000, 
                limit=5
            )
            
            if not recommendations:
                return "附近5公里内没有找到网吧，请尝试扩大搜索范围或更换位置。"
            
            result_lines = ["附近网吧推荐："]
            result_lines.append("")
            
            for i, rec in enumerate(recommendations, 1):
                result_lines.append(f"{i}. {rec.poi.name}")
                result_lines.append(f"   地址: {rec.poi.address}")
                if rec.poi.distance:
                    result_lines.append(f"   距离: {rec.poi.distance:.0f}米")
                if rec.poi.rating:
                    result_lines.append(f"   评分: {rec.poi.rating:.1f}星")
                
                result_lines.append("   套餐:")
                for pkg in rec.packages[:3]:
                    result_lines.append(f"     - {pkg.name}: {pkg.price:.0f}元/{pkg.duration_hours:.0f}小时")
                
                if rec.route:
                    distance_km = rec.route.distance / 1000
                    duration_min = rec.route.duration / 60
                    result_lines.append(f"   步行: {distance_km:.1f}公里，约{duration_min:.0f}分钟")
                
                result_lines.append(f"   综合评分: {rec.score:.1f}")
                result_lines.append("")
            
            result = "\n".join(result_lines)
            self._add_to_history(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Internet cafe search failed", {"error": str(e)})
            return f"搜索网吧时出错: {str(e)}"
    
    async def _handle_restaurant_command(self, message: str, chat_id: str) -> str:
        if not self.amap_client:
            return "高德地图服务未启用，请联系管理员配置API密钥。"
        
        if not self.user_location:
            return "请先设置您的位置。发送 /设置位置 您的地址 来设置位置。"
        
        log_info("Agent", "Handling restaurant command", {"location": self.user_location})
        
        try:
            pois = await self.amap_client.search_restaurants(self.user_location, radius=3000, limit=10)
            
            if not pois:
                return "附近3公里内没有找到餐厅。"
            
            sorted_pois = sorted(
                [p for p in pois if p.rating],
                key=lambda x: x.rating or 0,
                reverse=True
            )[:8]
            
            if not sorted_pois:
                sorted_pois = pois[:8]
            
            result_lines = ["附近餐厅推荐："]
            result_lines.append("")
            
            for i, poi in enumerate(sorted_pois, 1):
                result_lines.append(f"{i}. {poi.name}")
                result_lines.append(f"   地址: {poi.address}")
                if poi.distance:
                    result_lines.append(f"   距离: {poi.distance:.0f}米")
                if poi.rating:
                    result_lines.append(f"   评分: {poi.rating:.1f}星")
                if poi.cost:
                    result_lines.append(f"   人均: {poi.cost:.0f}元")
                if poi.tel:
                    result_lines.append(f"   电话: {poi.tel}")
                
                reasons = []
                if poi.rating and poi.rating >= 4.5:
                    reasons.append("口碑极佳")
                elif poi.rating and poi.rating >= 4.0:
                    reasons.append("评价不错")
                if poi.cost:
                    if poi.cost <= 30:
                        reasons.append("经济实惠")
                    elif poi.cost <= 60:
                        reasons.append("性价比适中")
                    else:
                        reasons.append("中高档消费")
                if poi.distance and poi.distance <= 500:
                    reasons.append("步行可达")
                
                if reasons:
                    result_lines.append(f"   推荐理由: {', '.join(reasons)}")
                
                result_lines.append("")
            
            result = "\n".join(result_lines)
            self._add_to_history(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Restaurant search failed", {"error": str(e)})
            return f"搜索餐厅时出错: {str(e)}"
    
    async def _handle_entertainment_command(self, message: str, chat_id: str) -> str:
        if not self.amap_client:
            return "高德地图服务未启用，请联系管理员配置API密钥。"
        
        if not self.user_location:
            return "请先设置您的位置。发送 /设置位置 您的地址 来设置位置。"
        
        result_lines = ["请选择娱乐场所类型："]
        result_lines.append("")
        result_lines.append("1. KTV")
        result_lines.append("2. 电影院")
        result_lines.append("3. 棋牌室")
        result_lines.append("4. 健身房")
        result_lines.append("5. 游乐场/电玩城")
        result_lines.append("6. 桌游馆/密室逃脱")
        result_lines.append("7. 酒吧/清吧")
        result_lines.append("8. 全部类型")
        result_lines.append("")
        result_lines.append("请回复 /选择娱乐 数字 来选择类型")
        result_lines.append("例如：/选择娱乐 1")
        
        result = "\n".join(result_lines)
        self._add_to_history(chat_id, message, result)
        return result
    
    async def _handle_entertainment_selection(self, message: str, chat_id: str) -> str:
        if not self.amap_client:
            return "高德地图服务未启用，请联系管理员配置API密钥。"
        
        if not self.user_location:
            return "请先设置您的位置。发送 /设置位置 您的地址 来设置位置。"
        
        selection = message.replace("/选择娱乐", "").strip()
        
        type_map = {
            "1": ("KTV", "KTV"),
            "2": ("电影院", "电影院"),
            "3": ("棋牌室", "棋牌室"),
            "4": ("健身房", "健身房"),
            "5": ("游乐场|电玩城", "游乐场/电玩城"),
            "6": ("桌游馆|密室逃脱", "桌游馆/密室逃脱"),
            "7": ("酒吧|清吧", "酒吧/清吧"),
            "8": ("娱乐|KTV|电影院|游乐场|健身房", "全部类型"),
        }
        
        if selection not in type_map:
            return "无效的选择，请输入1-8的数字。"
        
        keywords, type_name = type_map[selection]
        log_info("Agent", "Handling entertainment selection", {"type": type_name, "location": self.user_location})
        
        try:
            pois = await self.amap_client.search_poi(keywords, location=self.user_location, radius=3000, limit=10)
            
            if not pois:
                return f"附近3公里内没有找到{type_name}。"
            
            result_lines = [f"附近{type_name}推荐："]
            result_lines.append("")
            
            for i, poi in enumerate(pois[:8], 1):
                result_lines.append(f"{i}. {poi.name}")
                result_lines.append(f"   类型: {poi.type}")
                result_lines.append(f"   地址: {poi.address}")
                if poi.distance:
                    result_lines.append(f"   距离: {poi.distance:.0f}米")
                if poi.rating:
                    result_lines.append(f"   评分: {poi.rating:.1f}星")
                if poi.tel:
                    result_lines.append(f"   电话: {poi.tel}")
                
                reasons = []
                if poi.rating and poi.rating >= 4.5:
                    reasons.append("口碑极佳")
                elif poi.rating and poi.rating >= 4.0:
                    reasons.append("评价不错")
                if poi.distance and poi.distance <= 500:
                    reasons.append("步行可达")
                if poi.distance and poi.distance <= 1000:
                    reasons.append("距离适中")
                
                if reasons:
                    result_lines.append(f"   推荐理由: {', '.join(reasons)}")
                
                result_lines.append("")
            
            result = "\n".join(result_lines)
            self._add_to_history(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Entertainment selection search failed", {"error": str(e)})
            return f"搜索娱乐场所时出错: {str(e)}"
    
    async def _handle_cinema_command(self, message: str, chat_id: str) -> str:
        if not self.amap_client:
            return "高德地图服务未启用，请联系管理员配置API密钥。"
        
        if not self.user_location:
            return "请先设置您的位置。发送 /设置位置 您的地址 来设置位置。"
        
        log_info("Agent", "Handling cinema command", {"location": self.user_location})
        
        try:
            pois = await self.amap_client.search_cinemas(self.user_location, radius=5000, limit=8)
            
            if not pois:
                return "附近5公里内没有找到电影院。"
            
            sorted_pois = sorted(
                [p for p in pois if p.rating],
                key=lambda x: x.rating or 0,
                reverse=True
            )[:6]
            
            if not sorted_pois:
                sorted_pois = pois[:6]
            
            self.selected_cinema[chat_id] = {
                str(i): {"name": poi.name, "address": poi.address}
                for i, poi in enumerate(sorted_pois, 1)
            }
            
            result_lines = ["附近电影院推荐："]
            result_lines.append("")
            
            for i, poi in enumerate(sorted_pois, 1):
                result_lines.append(f"{i}. {poi.name}")
                result_lines.append(f"   地址: {poi.address}")
                if poi.distance:
                    result_lines.append(f"   距离: {poi.distance:.0f}米")
                if poi.rating:
                    result_lines.append(f"   评分: {poi.rating:.1f}星")
                if poi.tel:
                    result_lines.append(f"   电话: {poi.tel}")
                
                reasons = []
                if poi.rating and poi.rating >= 4.5:
                    reasons.append("口碑极佳")
                elif poi.rating and poi.rating >= 4.0:
                    reasons.append("评价不错")
                if poi.distance and poi.distance <= 1000:
                    reasons.append("步行可达")
                elif poi.distance and poi.distance <= 2000:
                    reasons.append("距离适中")
                
                if reasons:
                    result_lines.append(f"   推荐理由: {', '.join(reasons)}")
                
                result_lines.append("")
            
            result_lines.append("发送 /排片 数字 查看对应影院今日排片")
            result_lines.append("例如：/排片 1")
            result_lines.append("")
            result_lines.append("发送 /热映 查看正在热映的电影")
            
            result = "\n".join(result_lines)
            self._add_to_history(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Cinema search failed", {"error": str(e)})
            return f"搜索电影院时出错: {str(e)}"
    
    async def _handle_schedule_command(self, message: str, chat_id: str) -> str:
        if not self.movie_service:
            return "电影服务未启用，请联系管理员配置。"
        
        selection = message.replace("/排片", "").strip()
        
        if not selection:
            if chat_id in self.selected_cinema and self.selected_cinema[chat_id]:
                result_lines = ["请选择影院查看排片："]
                result_lines.append("")
                for idx, cinema in self.selected_cinema[chat_id].items():
                    result_lines.append(f"{idx}. {cinema['name']}")
                result_lines.append("")
                result_lines.append("发送 /排片 数字 查看对应影院排片")
                return "\n".join(result_lines)
            else:
                return "请先使用 /电影 搜索附近影院，然后选择影院查看排片。"
        
        if chat_id not in self.selected_cinema or selection not in self.selected_cinema[chat_id]:
            return "无效的影院选择，请先使用 /电影 搜索附近影院。"
        
        cinema = self.selected_cinema[chat_id][selection]
        
        log_info("Agent", "Handling schedule command", {"cinema": cinema['name']})
        
        try:
            schedule = await self.movie_service.get_cinema_schedule(
                cinema['name'],
                cinema['address']
            )
            
            result = self.movie_service.format_schedule(schedule)
            self._add_to_history(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Schedule query failed", {"error": str(e)})
            return f"查询排片时出错: {str(e)}"
    
    async def _handle_now_playing_command(self, message: str, chat_id: str) -> str:
        if not self.movie_service:
            return "电影服务未启用，请联系管理员配置。"
        
        log_info("Agent", "Handling now playing command")
        
        try:
            movies = await self.movie_service.get_now_playing()
            result = self.movie_service.format_movie_list(movies)
            self._add_to_history(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Now playing query failed", {"error": str(e)})
            return f"查询热映电影时出错: {str(e)}"
    
    async def _handle_spa_command(self, message: str, chat_id: str) -> str:
        if not self.amap_client:
            return "高德地图服务未启用，请联系管理员配置API密钥。"
        
        if not self.user_location:
            return "请先设置您的位置。发送 /设置位置 您的地址 来设置位置。\n例如：/设置位置 北京市海淀区中关村"
        
        log_info("Agent", "Handling spa command", {"location": self.user_location})
        
        try:
            pois = await self.amap_client.search_spa(self.user_location, radius=5000, limit=10)
            
            if not pois:
                return "附近5公里内没有找到洗浴按摩场所。"
            
            recommendations = await self.spa_service.get_recommendations(pois, limit=5)
            
            if not recommendations:
                return "附近没有找到合适的洗浴按摩场所。"
            
            result = self.spa_service.format_recommendations_list(recommendations)
            
            self._add_to_history(chat_id, message, result)
            return result
            
        except Exception as e:
            log_error("Agent", "Spa search failed", {"error": str(e)})
            return f"搜索洗浴按摩场所时出错: {str(e)}"
    
    async def _handle_set_location(self, message: str, chat_id: str) -> str:
        if not self.amap_client:
            return "高德地图服务未启用，无法解析地址。"
        
        address = message.replace("/设置位置", "").strip()
        
        if not address:
            return "请提供地址。例如：/设置位置 北京市海淀区中关村"
        
        try:
            location = await self.amap_client.geocode(address)
            
            if location:
                self.user_location = location
                result = f"位置已设置: {address}\n坐标: {location}"
                self._add_to_history(chat_id, message, result)
                return result
            else:
                return f"无法解析地址: {address}，请尝试更详细的地址。"
                
        except Exception as e:
            log_error("Agent", "Geocode failed", {"error": str(e)})
            return f"设置位置时出错: {str(e)}"
    
    async def _execute_tool(self, tool_call: dict) -> str:
        tool_name = tool_call.get("function", {}).get("name", "")
        args_str = tool_call.get("function", {}).get("arguments", "{}")
        
        try:
            args = json.loads(args_str) if isinstance(args_str, str) else args_str
        except json.JSONDecodeError:
            args = {}
        
        if tool_name in ["search_poi", "search_restaurants", "search_entertainment", 
                         "recommend_internet_cafes", "get_nearest_internet_cafe", 
                         "compare_internet_cafes", "get_route"]:
            if "location" not in args and self.user_location:
                args["location"] = self.user_location
        
        log_info("Agent", "Executing tool", {"tool": tool_name, "args": args})
        
        result = await self.tools.execute(tool_name, **args)
        
        if isinstance(result, dict):
            if result.get("success"):
                return json.dumps(result, ensure_ascii=False, indent=2)
            else:
                return f"Error: {result.get('error', 'Unknown error')}"
        
        return str(result)
