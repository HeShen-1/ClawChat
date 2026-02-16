import json
from typing import Dict, Any, Optional, List
from ..services.amap import AmapClient, POI
from ..utils import log_info, log_error


class AmapTool:
    def __init__(self, api_key: str):
        self.client = AmapClient(api_key)
    
    async def search_poi(self, keywords: str, location: Optional[str] = None, city: Optional[str] = None, radius: int = 3000) -> Dict[str, Any]:
        try:
            pois = await self.client.search_poi(keywords, location, city, radius)
            return {
                "success": True,
                "results": [poi.to_dict() for poi in pois],
                "count": len(pois)
            }
        except Exception as e:
            log_error("AmapTool", "search_poi failed", {"error": str(e)})
            return {"success": False, "error": str(e)}
    
    async def search_restaurants(self, location: str, radius: int = 3000) -> Dict[str, Any]:
        try:
            pois = await self.client.search_restaurants(location, radius)
            return {
                "success": True,
                "results": [poi.to_dict() for poi in pois],
                "count": len(pois)
            }
        except Exception as e:
            log_error("AmapTool", "search_restaurants failed", {"error": str(e)})
            return {"success": False, "error": str(e)}
    
    async def search_entertainment(self, location: str, radius: int = 3000) -> Dict[str, Any]:
        try:
            pois = await self.client.search_entertainment(location, radius)
            return {
                "success": True,
                "results": [poi.to_dict() for poi in pois],
                "count": len(pois)
            }
        except Exception as e:
            log_error("AmapTool", "search_entertainment failed", {"error": str(e)})
            return {"success": False, "error": str(e)}
    
    async def get_route(self, origin: str, destination: str) -> Dict[str, Any]:
        try:
            route = await self.client.get_route(origin, destination)
            if route:
                return {
                    "success": True,
                    "route": route.to_dict()
                }
            return {"success": False, "error": "Route not found"}
        except Exception as e:
            log_error("AmapTool", "get_route failed", {"error": str(e)})
            return {"success": False, "error": str(e)}
    
    async def geocode(self, address: str, city: Optional[str] = None) -> Dict[str, Any]:
        try:
            location = await self.client.geocode(address, city)
            if location:
                return {
                    "success": True,
                    "location": location
                }
            return {"success": False, "error": "Location not found"}
        except Exception as e:
            log_error("AmapTool", "geocode failed", {"error": str(e)})
            return {"success": False, "error": str(e)}
    
    async def regeocode(self, location: str) -> Dict[str, Any]:
        try:
            result = await self.client.regeocode(location)
            if result:
                return {
                    "success": True,
                    "address": result
                }
            return {"success": False, "error": "Address not found"}
        except Exception as e:
            log_error("AmapTool", "regeocode failed", {"error": str(e)})
            return {"success": False, "error": str(e)}
    
    async def close(self):
        await self.client.close()
    
    def format_poi_list(self, pois: List[POI], title: str = "搜索结果") -> str:
        if not pois:
            return f"{title}: 没有找到相关地点"
        
        lines = [f"📍 {title}:\n"]
        for i, poi in enumerate(pois[:10], 1):
            lines.append(f"{i}. {poi.name}")
            lines.append(f"   地址: {poi.address}")
            if poi.distance:
                lines.append(f"   距离: {poi.distance:.0f}米")
            if poi.rating:
                lines.append(f"   评分: {poi.rating:.1f}⭐")
            lines.append("")
        
        return "\n".join(lines)
