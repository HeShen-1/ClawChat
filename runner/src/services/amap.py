import aiohttp
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from ..utils import log_info, log_error


@dataclass
class POI:
    id: str
    name: str
    type: str
    address: str
    location: str
    distance: Optional[float] = None
    rating: Optional[float] = None
    cost: Optional[float] = None
    tel: Optional[str] = None
    photos: List[str] = None
    deep_type: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "address": self.address,
            "location": self.location,
            "distance": self.distance,
            "rating": self.rating,
            "cost": self.cost,
            "tel": self.tel,
            "photos": self.photos or [],
            "deep_type": self.deep_type
        }


@dataclass
class RouteStep:
    instruction: str
    road: str
    distance: float
    duration: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "instruction": self.instruction,
            "road": self.road,
            "distance": self.distance,
            "duration": self.duration
        }


@dataclass
class Route:
    distance: float
    duration: float
    steps: List[RouteStep]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "distance": self.distance,
            "duration": self.duration,
            "steps": [s.to_dict() for s in self.steps]
        }


class AmapClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://restapi.amap.com/v3"
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def search_poi(
        self,
        keywords: str,
        location: Optional[str] = None,
        city: Optional[str] = None,
        radius: int = 3000,
        limit: int = 10
    ) -> List[POI]:
        url = f"{self.base_url}/place/around"
        params = {
            "key": self.api_key,
            "keywords": keywords,
            "offset": limit,
            "extensions": "all"
        }
        
        if location:
            params["location"] = location
            params["radius"] = radius
        if city:
            params["city"] = city
        
        try:
            session = await self._get_session()
            async with session.get(url, params=params) as response:
                data = await response.json()
                
                if data.get("status") != "1":
                    log_error("Amap", "POI search failed", {"info": data.get("info")})
                    return []
                
                pois = []
                for item in data.get("pois", []):
                    photos = []
                    if item.get("photos"):
                        photos = [p.get("url", "") for p in item.get("photos", []) if p.get("url")]
                    
                    deep_type = None
                    deep_type_info = item.get("deep_type", "")
                    if deep_type_info:
                        deep_type = deep_type_info
                    
                    poi = POI(
                        id=item.get("id", ""),
                        name=item.get("name", ""),
                        type=item.get("type", ""),
                        address=item.get("address", ""),
                        location=item.get("location", ""),
                        distance=float(item.get("distance", 0)) if item.get("distance") else None,
                        rating=float(item.get("biz_ext", {}).get("rating", 0)) if item.get("biz_ext", {}).get("rating") else None,
                        cost=float(item.get("biz_ext", {}).get("cost", 0)) if item.get("biz_ext", {}).get("cost") else None,
                        tel=item.get("tel", ""),
                        photos=photos,
                        deep_type=deep_type
                    )
                    pois.append(poi)
                
                log_info("Amap", "POI search completed", {"keywords": keywords, "count": len(pois)})
                return pois
                
        except Exception as e:
            log_error("Amap", "POI search error", {"error": str(e)})
            return []
    
    async def search_restaurants(
        self,
        location: str,
        radius: int = 3000,
        limit: int = 10
    ) -> List[POI]:
        return await self.search_poi("餐厅|美食", location=location, radius=radius, limit=limit)
    
    async def search_entertainment(
        self,
        location: str,
        radius: int = 3000,
        limit: int = 10
    ) -> List[POI]:
        return await self.search_poi("娱乐|KTV|电影院|游乐场", location=location, radius=radius, limit=limit)
    
    async def search_internet_cafes(
        self,
        location: str,
        radius: int = 5000,
        limit: int = 10
    ) -> List[POI]:
        return await self.search_poi("网吧|网咖", location=location, radius=radius, limit=limit)
    
    async def search_spa(
        self,
        location: str,
        radius: int = 5000,
        limit: int = 10
    ) -> List[POI]:
        return await self.search_poi("洗浴|足浴|按摩|SPA|养生|足疗|汗蒸", location=location, radius=radius, limit=limit)
    
    async def search_cafes(
        self,
        location: str,
        radius: int = 3000,
        limit: int = 10
    ) -> List[POI]:
        return await self.search_poi("咖啡|咖啡馆|咖啡厅|星巴克|瑞幸|Costa", location=location, radius=radius, limit=limit)
    
    async def search_around(
        self,
        location: str,
        keywords: str,
        radius: int = 3000,
        limit: int = 10
    ) -> List[POI]:
        """通用周边搜索方法"""
        return await self.search_poi(keywords, location=location, radius=radius, limit=limit)
    
    async def get_route(
        self,
        origin: str,
        destination: str,
        strategy: int = 0
    ) -> Optional[Route]:
        url = f"{self.base_url}/direction/walking"
        params = {
            "key": self.api_key,
            "origin": origin,
            "destination": destination,
            "strategy": strategy
        }
        
        try:
            session = await self._get_session()
            async with session.get(url, params=params) as response:
                data = await response.json()
                
                if data.get("status") != "1":
                    log_error("Amap", "Route planning failed", {"info": data.get("info")})
                    return None
                
                route_data = data.get("route", {})
                path = route_data.get("paths", [{}])[0]
                
                steps = []
                for step in path.get("steps", []):
                    route_step = RouteStep(
                        instruction=step.get("instruction", ""),
                        road=step.get("road", ""),
                        distance=float(step.get("distance", 0)),
                        duration=float(step.get("duration", 0))
                    )
                    steps.append(route_step)
                
                route = Route(
                    distance=float(path.get("distance", 0)),
                    duration=float(path.get("duration", 0)),
                    steps=steps
                )
                
                log_info("Amap", "Route planned", {
                    "distance": route.distance,
                    "duration": route.duration
                })
                return route
                
        except Exception as e:
            log_error("Amap", "Route planning error", {"error": str(e)})
            return None
    
    async def geocode(self, address: str, city: Optional[str] = None) -> Optional[str]:
        url = f"{self.base_url}/geocode/geo"
        params = {
            "key": self.api_key,
            "address": address
        }
        if city:
            params["city"] = city
        
        try:
            session = await self._get_session()
            async with session.get(url, params=params) as response:
                data = await response.json()
                
                if data.get("status") != "1" or not data.get("geocodes"):
                    return None
                
                return data["geocodes"][0].get("location")
                
        except Exception as e:
            log_error("Amap", "Geocode error", {"error": str(e)})
            return None
    
    async def regeocode(self, location: str) -> Optional[Dict[str, Any]]:
        url = f"{self.base_url}/geocode/regeo"
        params = {
            "key": self.api_key,
            "location": location,
            "extensions": "base"
        }
        
        try:
            session = await self._get_session()
            async with session.get(url, params=params) as response:
                data = await response.json()
                
                if data.get("status") != "1":
                    return None
                
                regeocode = data.get("regeocode", {})
                return {
                    "formatted_address": regeocode.get("formatted_address", ""),
                    "province": regeocode.get("addressComponent", {}).get("province", ""),
                    "city": regeocode.get("addressComponent", {}).get("city", ""),
                    "district": regeocode.get("addressComponent", {}).get("district", "")
                }
                
        except Exception as e:
            log_error("Amap", "Regeocode error", {"error": str(e)})
            return None
