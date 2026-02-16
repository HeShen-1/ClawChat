import json
from typing import Dict, Any, Optional, List
from ..services.amap import AmapClient
from ..services.internet_cafe import InternetCafeService, InternetCafeRecommendation
from ..utils import log_info, log_error


class InternetCafeTool:
    def __init__(self, amap_api_key: str):
        self.amap_client = AmapClient(amap_api_key)
        self.service = InternetCafeService(self.amap_client)
    
    async def recommend_internet_cafes(self, location: str, radius: int = 5000, limit: int = 5) -> Dict[str, Any]:
        try:
            recommendations = await self.service.recommend(location, radius, limit)
            return {
                "success": True,
                "recommendations": [rec.to_dict() for rec in recommendations],
                "count": len(recommendations)
            }
        except Exception as e:
            log_error("InternetCafeTool", "recommend_internet_cafes failed", {"error": str(e)})
            return {"success": False, "error": str(e)}
    
    async def get_nearest_internet_cafe(self, location: str, radius: int = 3000) -> Dict[str, Any]:
        try:
            rec = await self.service.get_nearest(location, radius)
            if rec:
                return {
                    "success": True,
                    "recommendation": rec.to_dict(),
                    "formatted": self.service.format_recommendation(rec)
                }
            return {"success": False, "error": "No internet cafe found nearby"}
        except Exception as e:
            log_error("InternetCafeTool", "get_nearest_internet_cafe failed", {"error": str(e)})
            return {"success": False, "error": str(e)}
    
    async def compare_internet_cafes(self, location: str, radius: int = 5000) -> Dict[str, Any]:
        try:
            recommendations = await self.service.recommend(location, radius, limit=5, with_route=True)
            
            if not recommendations:
                return {"success": False, "error": "No internet cafes found"}
            
            comparison = {
                "by_distance": sorted(
                    [r.to_dict() for r in recommendations if r.poi.distance],
                    key=lambda x: x["poi"]["distance"]
                )[:3],
                "by_rating": sorted(
                    [r.to_dict() for r in recommendations if r.poi.rating],
                    key=lambda x: x["poi"]["rating"] or 0,
                    reverse=True
                )[:3],
                "by_score": sorted(
                    [r.to_dict() for r in recommendations],
                    key=lambda x: x["score"],
                    reverse=True
                )[:3]
            }
            
            return {
                "success": True,
                "comparison": comparison,
                "formatted": self.service.format_recommendations_list(recommendations)
            }
        except Exception as e:
            log_error("InternetCafeTool", "compare_internet_cafes failed", {"error": str(e)})
            return {"success": False, "error": str(e)}
    
    async def close(self):
        await self.amap_client.close()
    
    def format_recommendation(self, rec_dict: Dict[str, Any]) -> str:
        lines = [
            f"【{rec_dict['name']}】",
            f"📍 地址: {rec_dict['address']}",
        ]
        
        if rec_dict.get("distance"):
            lines.append(f"📏 距离: {rec_dict['distance']:.0f}米")
        
        if rec_dict.get("rating"):
            lines.append(f"⭐ 评分: {rec_dict['rating']:.1f}/5.0")
        
        if rec_dict.get("packages"):
            lines.append("\n💰 套餐信息:")
            for pkg in rec_dict["packages"][:3]:
                lines.append(f"  • {pkg['name']}: ¥{pkg['price']:.0f}/{pkg['duration_hours']:.0f}小时")
        
        if rec_dict.get("route"):
            route = rec_dict["route"]
            distance_km = route["distance"] / 1000
            duration_min = route["duration"] / 60
            lines.append(f"\n🚶 步行: {distance_km:.1f}公里, 约{duration_min:.0f}分钟")
        
        lines.append(f"\n📊 综合评分: {rec_dict['score']:.1f}")
        
        return "\n".join(lines)
