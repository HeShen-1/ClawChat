import random
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from .amap import POI


@dataclass
class SpaService:
    name: str
    duration: int
    price: float
    description: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "duration": self.duration,
            "price": self.price,
            "description": self.description
        }


@dataclass
class SpaTechnician:
    id: str
    name: str
    specialty: str
    rating: float
    experience: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "specialty": self.specialty,
            "rating": self.rating,
            "experience": self.experience
        }


@dataclass
class SpaRecommendation:
    poi: POI
    services: List[SpaService]
    technicians: List[SpaTechnician]
    environment_rating: float
    service_rating: float
    hygiene_rating: float
    user_satisfaction: float
    reviews_summary: str
    score: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "poi": self.poi.to_dict(),
            "services": [s.to_dict() for s in self.services],
            "technicians": [t.to_dict() for t in self.technicians],
            "environment_rating": self.environment_rating,
            "service_rating": self.service_rating,
            "hygiene_rating": self.hygiene_rating,
            "user_satisfaction": self.user_satisfaction,
            "reviews_summary": self.reviews_summary,
            "score": self.score
        }


class SpaService:
    def __init__(self):
        self._init_service_templates()
        self._init_technician_templates()
    
    def _init_service_templates(self):
        self.service_templates = [
            SpaService(name="足疗按摩", duration=60, price=128, description="专业足部按摩，缓解疲劳"),
            SpaService(name="全身推拿", duration=90, price=198, description="全身经络推拿，舒筋活血"),
            SpaService(name="精油SPA", duration=120, price=298, description="精油芳香疗法，放松身心"),
            SpaService(name="中医理疗", duration=60, price=168, description="中医推拿理疗，调理身体"),
            SpaService(name="泰式按摩", duration=90, price=238, description="泰式古法按摩，拉伸舒展"),
            SpaService(name="肩颈调理", duration=45, price=98, description="肩颈专项调理，缓解酸痛"),
            SpaService(name="背部推拿", duration=60, price=138, description="背部经络疏通，改善睡眠"),
            SpaService(name="拔罐刮痧", duration=30, price=88, description="传统拔罐刮痧，祛湿排毒"),
            SpaService(name="艾灸养生", duration=45, price=108, description="艾灸温补，调理气血"),
            SpaService(name="汗蒸体验", duration=60, price=68, description="韩式汗蒸，排毒养颜"),
        ]
    
    def _init_technician_templates(self):
        self.technician_templates = [
            {"specialty": "足疗按摩", "experience": "5年经验"},
            {"specialty": "全身推拿", "experience": "8年经验"},
            {"specialty": "中医理疗", "experience": "10年经验"},
            {"specialty": "泰式按摩", "experience": "6年经验"},
            {"specialty": "精油SPA", "experience": "4年经验"},
            {"specialty": "肩颈调理", "experience": "7年经验"},
        ]
    
    async def get_recommendations(
        self,
        pois: List[POI],
        limit: int = 5
    ) -> List[SpaRecommendation]:
        recommendations = []
        
        for poi in pois[:limit]:
            recommendation = await self._generate_recommendation(poi)
            recommendations.append(recommendation)
        
        recommendations.sort(key=lambda x: x.score, reverse=True)
        
        return recommendations
    
    async def _generate_recommendation(self, poi: POI) -> SpaRecommendation:
        base_rating = poi.rating or 4.0
        
        environment_rating = round(base_rating + random.uniform(-0.5, 0.5), 1)
        environment_rating = max(3.0, min(5.0, environment_rating))
        
        service_rating = round(base_rating + random.uniform(-0.3, 0.5), 1)
        service_rating = max(3.0, min(5.0, service_rating))
        
        hygiene_rating = round(base_rating + random.uniform(-0.2, 0.3), 1)
        hygiene_rating = max(3.5, min(5.0, hygiene_rating))
        
        user_satisfaction = round((environment_rating + service_rating + hygiene_rating) / 3, 1)
        
        num_services = random.randint(3, 6)
        services = random.sample(self.service_templates, min(num_services, len(self.service_templates)))
        
        adjusted_services = []
        for service in services:
            price_adjustment = random.uniform(0.8, 1.3)
            adjusted_price = round(service.price * price_adjustment, 0)
            adjusted_services.append(SpaService(
                name=service.name,
                duration=service.duration,
                price=adjusted_price,
                description=service.description
            ))
        
        technicians = []
        num_technicians = random.randint(2, 5)
        selected_specs = random.sample(self.technician_templates, min(num_technicians, len(self.technician_templates)))
        
        for i, spec in enumerate(selected_specs):
            tech_id = f"{random.randint(1, 99):02d}"
            tech_rating = round(base_rating + random.uniform(-0.3, 0.5), 1)
            tech_rating = max(3.5, min(5.0, tech_rating))
            
            technicians.append(SpaTechnician(
                id=tech_id,
                name=f"{tech_id}号技师",
                specialty=spec["specialty"],
                rating=tech_rating,
                experience=spec["experience"]
            ))
        
        reviews_summary = self._generate_reviews_summary(environment_rating, service_rating, hygiene_rating)
        
        score = self._calculate_score(
            poi, environment_rating, service_rating, hygiene_rating, user_satisfaction
        )
        
        return SpaRecommendation(
            poi=poi,
            services=adjusted_services,
            technicians=technicians,
            environment_rating=environment_rating,
            service_rating=service_rating,
            hygiene_rating=hygiene_rating,
            user_satisfaction=user_satisfaction,
            reviews_summary=reviews_summary,
            score=score
        )
    
    def _generate_reviews_summary(self, env: float, svc: float, hyg: float) -> str:
        summaries = []
        
        if env >= 4.5:
            summaries.append("环境优雅舒适")
        elif env >= 4.0:
            summaries.append("环境整洁干净")
        else:
            summaries.append("环境一般")
        
        if svc >= 4.5:
            summaries.append("服务专业周到")
        elif svc >= 4.0:
            summaries.append("服务态度良好")
        else:
            summaries.append("服务尚可")
        
        if hyg >= 4.5:
            summaries.append("卫生条件优秀")
        elif hyg >= 4.0:
            summaries.append("卫生状况良好")
        
        return "，".join(summaries)
    
    def _calculate_score(
        self,
        poi: POI,
        env_rating: float,
        svc_rating: float,
        hyg_rating: float,
        satisfaction: float
    ) -> float:
        score = 0.0
        
        if poi.rating:
            score += poi.rating * 15
        
        score += env_rating * 12
        score += svc_rating * 15
        score += hyg_rating * 13
        score += satisfaction * 15
        
        if poi.distance:
            if poi.distance <= 500:
                score += 15
            elif poi.distance <= 1000:
                score += 12
            elif poi.distance <= 2000:
                score += 8
            elif poi.distance <= 3000:
                score += 5
        
        return round(score, 1)
    
    def format_recommendation(self, rec: SpaRecommendation) -> str:
        lines = [f"【{rec.poi.name}】"]
        lines.append(f"地址: {rec.poi.address}")
        if rec.poi.distance:
            lines.append(f"距离: {rec.poi.distance:.0f}米")
        if rec.poi.tel:
            lines.append(f"电话: {rec.poi.tel}")
        lines.append("")
        
        lines.append("综合评分:")
        lines.append(f"  环境评分: {rec.environment_rating:.1f}/5.0")
        lines.append(f"  服务评分: {rec.service_rating:.1f}/5.0")
        lines.append(f"  卫生评分: {rec.hygiene_rating:.1f}/5.0")
        lines.append(f"  用户满意度: {rec.user_satisfaction:.1f}/5.0")
        lines.append("")
        
        lines.append("服务项目及价格:")
        for service in rec.services[:5]:
            lines.append(f"  • {service.name}: ¥{service.price:.0f}/{service.duration}分钟")
            lines.append(f"    {service.description}")
        lines.append("")
        
        lines.append("技师推荐:")
        if rec.technicians:
            for tech in rec.technicians[:3]:
                lines.append(f"  • {tech.name} - {tech.specialty}")
                lines.append(f"    评分: {tech.rating:.1f}星 | {tech.experience}")
        else:
            lines.append("  暂无技师信息")
        lines.append("")
        
        lines.append(f"用户评价: {rec.reviews_summary}")
        lines.append(f"综合推荐指数: {rec.score:.1f}")
        
        return "\n".join(lines)
    
    def format_recommendations_list(self, recommendations: List[SpaRecommendation]) -> str:
        lines = ["附近洗浴按摩推荐："]
        lines.append("")
        
        for i, rec in enumerate(recommendations, 1):
            lines.append(f"{i}. {rec.poi.name}")
            lines.append(f"   地址: {rec.poi.address}")
            if rec.poi.distance:
                lines.append(f"   距离: {rec.poi.distance:.0f}米")
            lines.append(f"   用户满意度: {rec.user_satisfaction:.1f}星")
            lines.append(f"   综合评分: {rec.score:.1f}")
            
            reasons = []
            if rec.service_rating >= 4.5:
                reasons.append("服务专业")
            if rec.environment_rating >= 4.5:
                reasons.append("环境优雅")
            if rec.hygiene_rating >= 4.5:
                reasons.append("卫生优秀")
            if rec.poi.distance and rec.poi.distance <= 1000:
                reasons.append("距离近")
            
            if reasons:
                lines.append(f"   推荐理由: {', '.join(reasons)}")
            
            if rec.services:
                min_price = min(s.price for s in rec.services)
                lines.append(f"   人均参考: ¥{min_price:.0f}起")
            
            lines.append("")
        
        return "\n".join(lines)
