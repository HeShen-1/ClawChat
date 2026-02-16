import random
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from .amap import POI, AmapClient


@dataclass
class SpaRecommendation:
    name: str
    address: str
    distance: Optional[float]
    rating: Optional[float]
    price: Optional[float]
    phone: Optional[str]
    technicians: List[Dict[str, Any]]
    highlights: List[str]
    score: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "address": self.address,
            "distance": self.distance,
            "rating": self.rating,
            "price": self.price,
            "phone": self.phone,
            "technicians": self.technicians,
            "highlights": self.highlights,
            "score": self.score
        }


class SpaService:
    def __init__(self, amap_client: Optional[AmapClient] = None):
        self.amap = amap_client
        self._init_technician_templates()
        self._init_highlights()
    
    def set_amap_client(self, amap_client: AmapClient):
        self.amap = amap_client
    
    def _init_technician_templates(self):
        self.technician_templates = [
            {"specialty": "足疗按摩", "experience": "5年经验"},
            {"specialty": "全身推拿", "experience": "8年经验"},
            {"specialty": "中医理疗", "experience": "10年经验"},
            {"specialty": "泰式按摩", "experience": "6年经验"},
            {"specialty": "精油SPA", "experience": "4年经验"},
            {"specialty": "肩颈调理", "experience": "7年经验"},
        ]
    
    def _init_highlights(self):
        self.highlight_templates = [
            "环境优雅", "服务周到", "技术专业", "价格实惠",
            "设施齐全", "停车方便", "包间私密", "24小时营业"
        ]
    
    async def recommend(
        self,
        location: str,
        radius: int = 5000,
        limit: int = 5
    ) -> List[SpaRecommendation]:
        if not self.amap:
            return []
        
        pois = await self.amap.search_spa(location, radius=radius, limit=limit)
        
        recommendations = []
        for poi in pois[:limit]:
            rec = self._generate_recommendation(poi)
            recommendations.append(rec)
        
        recommendations.sort(key=lambda x: x.score, reverse=True)
        return recommendations
    
    def _generate_recommendation(self, poi: POI) -> SpaRecommendation:
        base_rating = poi.rating or 4.0
        
        technicians = []
        num_technicians = random.randint(2, 4)
        selected_specs = random.sample(
            self.technician_templates, 
            min(num_technicians, len(self.technician_templates))
        )
        
        for spec in selected_specs:
            tech_id = f"{random.randint(1, 99):02d}"
            tech_rating = round(base_rating + random.uniform(-0.3, 0.5), 1)
            tech_rating = max(3.5, min(5.0, tech_rating))
            
            technicians.append({
                "id": tech_id,
                "name": f"{tech_id}号技师",
                "specialty": spec["specialty"],
                "rating": tech_rating,
                "experience": spec["experience"]
            })
        
        num_highlights = random.randint(2, 4)
        highlights = random.sample(
            self.highlight_templates, 
            min(num_highlights, len(self.highlight_templates))
        )
        
        score = self._calculate_score(poi)
        
        return SpaRecommendation(
            name=poi.name,
            address=poi.address,
            distance=poi.distance,
            rating=poi.rating,
            price=poi.cost,
            phone=poi.tel,
            technicians=technicians,
            highlights=highlights,
            score=score
        )
    
    def _calculate_score(self, poi: POI) -> float:
        score = 0.0
        
        if poi.rating:
            score += poi.rating * 15
        
        if poi.distance:
            if poi.distance <= 500:
                score += 20
            elif poi.distance <= 1000:
                score += 15
            elif poi.distance <= 2000:
                score += 10
            elif poi.distance <= 3000:
                score += 5
        
        return round(score, 1)
