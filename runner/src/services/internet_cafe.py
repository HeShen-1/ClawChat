from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from .amap import AmapClient, POI, Route
from ..utils import log_info, log_error


@dataclass
class InternetCafePackage:
    name: str
    price: float
    duration_hours: float
    description: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "price": self.price,
            "duration_hours": self.duration_hours,
            "description": self.description
        }


@dataclass
class InternetCafeRecommendation:
    poi: POI
    packages: List[InternetCafePackage]
    route: Optional[Route]
    score: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.poi.name,
            "address": self.poi.address,
            "distance": self.poi.distance,
            "rating": self.poi.rating,
            "packages": [p.to_dict() for p in self.packages],
            "route": self.route.to_dict() if self.route else None,
            "score": round(self.score, 2)
        }


DEFAULT_PACKAGES = [
    InternetCafePackage("临时卡", 5.0, 1.0, "按小时计费，适合短时间使用"),
    InternetCafePackage("会员卡", 3.0, 1.0, "会员价，需办理会员卡"),
    InternetCafePackage("包夜卡", 25.0, 12.0, "夜间时段使用，性价比高"),
    InternetCafePackage("日卡", 35.0, 24.0, "全天使用，不限时段"),
    InternetCafePackage("周卡", 150.0, 168.0, "一周内无限使用"),
]


class InternetCafeService:
    def __init__(self, amap_client: AmapClient):
        self.amap = amap_client
        self.cafe_packages: Dict[str, List[InternetCafePackage]] = {}
    
    def set_cafe_packages(self, cafe_id: str, packages: List[InternetCafePackage]):
        self.cafe_packages[cafe_id] = packages
    
    def _get_packages(self, cafe_id: str) -> List[InternetCafePackage]:
        return self.cafe_packages.get(cafe_id, DEFAULT_PACKAGES)
    
    def _calculate_score(
        self,
        poi: POI,
        distance_weight: float = 0.4,
        rating_weight: float = 0.3,
        cost_weight: float = 0.3
    ) -> float:
        distance_score = 0.0
        if poi.distance is not None:
            max_distance = 5000.0
            distance_score = max(0, (max_distance - poi.distance) / max_distance) * 100
        
        rating_score = 0.0
        if poi.rating is not None:
            rating_score = (poi.rating / 5.0) * 100
        
        cost_score = 50.0
        if poi.cost is not None:
            max_cost = 100.0
            cost_score = max(0, (max_cost - poi.cost) / max_cost) * 100
        
        total_score = (
            distance_score * distance_weight +
            rating_score * rating_weight +
            cost_score * cost_weight
        )
        
        return total_score
    
    async def recommend(
        self,
        location: str,
        radius: int = 5000,
        limit: int = 5,
        with_route: bool = True
    ) -> List[InternetCafeRecommendation]:
        log_info("InternetCafe", "Searching internet cafes", {"location": location, "radius": radius})
        
        pois = await self.amap.search_internet_cafes(location, radius=radius, limit=limit)
        
        if not pois:
            log_info("InternetCafe", "No internet cafes found")
            return []
        
        recommendations = []
        
        for poi in pois:
            packages = self._get_packages(poi.id)
            score = self._calculate_score(poi)
            
            route = None
            if with_route and poi.location:
                route = await self.amap.get_route(location, poi.location)
            
            recommendation = InternetCafeRecommendation(
                poi=poi,
                packages=packages,
                route=route,
                score=score
            )
            recommendations.append(recommendation)
        
        recommendations.sort(key=lambda x: x.score, reverse=True)
        
        log_info("InternetCafe", "Recommendations generated", {"count": len(recommendations)})
        
        return recommendations
    
    async def get_nearest(
        self,
        location: str,
        radius: int = 3000
    ) -> Optional[InternetCafeRecommendation]:
        recommendations = await self.recommend(location, radius=radius, limit=1)
        return recommendations[0] if recommendations else None
    
    def format_recommendation(self, rec: InternetCafeRecommendation) -> str:
        lines = [
            f"【{rec.poi.name}】",
            f"📍 地址: {rec.poi.address}",
        ]
        
        if rec.poi.distance:
            lines.append(f"📏 距离: {rec.poi.distance:.0f}米")
        
        if rec.poi.rating:
            lines.append(f"⭐ 评分: {rec.poi.rating:.1f}/5.0")
        
        lines.append("\n💰 套餐信息:")
        for pkg in rec.packages[:3]:
            lines.append(f"  • {pkg.name}: ¥{pkg.price:.0f}/{pkg.duration_hours:.0f}小时 ({pkg.description})")
        
        if rec.route:
            distance_km = rec.route.distance / 1000
            duration_min = rec.route.duration / 60
            lines.append(f"\n🚶 步行: {distance_km:.1f}公里, 约{duration_min:.0f}分钟")
        
        lines.append(f"\n📊 综合评分: {rec.score:.1f}")
        
        return "\n".join(lines)
    
    def format_recommendations_list(self, recommendations: List[InternetCafeRecommendation]) -> str:
        if not recommendations:
            return "附近没有找到网吧，请尝试扩大搜索范围。"
        
        lines = ["🎮 附近网吧推荐:\n"]
        
        for i, rec in enumerate(recommendations, 1):
            lines.append(f"{i}. {rec.poi.name}")
            if rec.poi.distance:
                lines.append(f"   距离: {rec.poi.distance:.0f}米")
            if rec.poi.rating:
                lines.append(f"   评分: {rec.poi.rating:.1f}⭐")
            lines.append(f"   综合评分: {rec.score:.1f}")
            lines.append("")
        
        return "\n".join(lines)
