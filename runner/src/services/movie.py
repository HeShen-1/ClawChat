import aiohttp
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from datetime import datetime, timedelta
import random
from ..utils import log_info, log_error


@dataclass
class Movie:
    id: str
    name: str
    duration: int
    rating: float
    genres: List[str]
    director: str
    actors: List[str]
    poster: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "duration": self.duration,
            "rating": self.rating,
            "genres": self.genres,
            "director": self.director,
            "actors": self.actors,
            "poster": self.poster
        }


@dataclass
class Showtime:
    movie: Movie
    start_time: str
    end_time: str
    hall: str
    price: float
    language: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "movie": self.movie.to_dict(),
            "start_time": self.start_time,
            "end_time": self.end_time,
            "hall": self.hall,
            "price": self.price,
            "language": self.language
        }


@dataclass
class CinemaSchedule:
    cinema_name: str
    cinema_address: str
    date: str
    showtimes: List[Showtime]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "cinema_name": self.cinema_name,
            "cinema_address": self.cinema_address,
            "date": self.date,
            "showtimes": [s.to_dict() for s in self.showtimes]
        }


class MovieService:
    def __init__(self, api_key: str = None, api_type: str = "mock"):
        self.api_key = api_key
        self.api_type = api_type
        self.session: Optional[aiohttp.ClientSession] = None
        self._init_mock_movies()
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
    
    def _init_mock_movies(self):
        self.mock_movies = [
            Movie(
                id="1",
                name="哪吒之魔童闹海",
                duration=144,
                rating=9.2,
                genres=["动画", "奇幻", "喜剧"],
                director="饺子",
                actors=["吕艳婷", "囧森瑟夫", "瀚墨"],
                poster=""
            ),
            Movie(
                id="2",
                name="唐探1900",
                duration=136,
                rating=8.5,
                genres=["喜剧", "悬疑", "动作"],
                director="陈思诚",
                actors=["王宝强", "刘昊然", "张译"],
                poster=""
            ),
            Movie(
                id="3",
                name="封神第二部",
                duration=150,
                rating=8.8,
                genres=["奇幻", "动作", "冒险"],
                director="乌尔善",
                actors=["黄渤", "费翔", "李雪健"],
                poster=""
            ),
            Movie(
                id="4",
                name="熊出没·重启未来",
                duration=100,
                rating=7.5,
                genres=["动画", "冒险", "喜剧"],
                director="林汇达",
                actors=["张伟", "张秉君", "谭笑"],
                poster=""
            ),
            Movie(
                id="5",
                name="射雕英雄传：侠之大者",
                duration=145,
                rating=8.0,
                genres=["武侠", "动作", "爱情"],
                director="徐克",
                actors=["肖战", "庄达菲", "梁家辉"],
                poster=""
            ),
            Movie(
                id="6",
                name="蛟龙行动",
                duration=130,
                rating=7.8,
                genres=["动作", "战争"],
                director="林超贤",
                actors=["黄轩", "于适", "杜江"],
                poster=""
            ),
        ]
    
    async def get_now_playing(self, city: str = "北京") -> List[Movie]:
        if self.api_type == "mock":
            return self.mock_movies
        
        return self.mock_movies
    
    async def get_cinema_schedule(
        self,
        cinema_name: str,
        cinema_address: str,
        date: str = None
    ) -> CinemaSchedule:
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")
        
        showtimes = await self._generate_showtimes(cinema_name, date)
        
        return CinemaSchedule(
            cinema_name=cinema_name,
            cinema_address=cinema_address,
            date=date,
            showtimes=showtimes
        )
    
    async def _generate_showtimes(self, cinema_name: str, date: str) -> List[Showtime]:
        showtimes = []
        
        time_slots = [
            ("09:30", "11:54"),
            ("10:00", "12:24"),
            ("11:00", "13:24"),
            ("13:30", "15:54"),
            ("14:00", "16:24"),
            ("15:30", "17:54"),
            ("16:00", "18:24"),
            ("18:00", "20:24"),
            ("19:00", "21:24"),
            ("19:30", "21:54"),
            ("20:00", "22:24"),
            ("21:00", "23:24"),
            ("21:30", "23:54"),
        ]
        
        languages = ["国语2D", "国语3D", "IMAX 3D", "杜比全景声", "4DX"]
        halls = ["1号厅", "2号厅", "3号厅", "IMAX厅", "杜比厅", "VIP厅"]
        
        num_showtimes = random.randint(8, 12)
        selected_slots = random.sample(time_slots, min(num_showtimes, len(time_slots)))
        selected_slots.sort(key=lambda x: x[0])
        
        for start, end in selected_slots:
            movie = random.choice(self.mock_movies)
            
            duration_hours = movie.duration // 60
            duration_mins = movie.duration % 60
            
            start_hour, start_min = map(int, start.split(":"))
            end_hour = start_hour + duration_hours
            end_min = start_min + duration_mins
            if end_min >= 60:
                end_hour += 1
                end_min -= 60
            actual_end = f"{end_hour:02d}:{end_min:02d}"
            
            base_price = 35
            if "IMAX" in movie.name or "3D" in movie.name:
                base_price = 65
            price = base_price + random.randint(-10, 20)
            
            hall = random.choice(halls)
            language = random.choice(languages)
            
            if "IMAX" in hall:
                language = "IMAX 3D"
                price += 30
            elif "杜比" in hall:
                language = "杜比全景声"
                price += 20
            elif "VIP" in hall:
                price += 25
            
            showtimes.append(Showtime(
                movie=movie,
                start_time=start,
                end_time=actual_end,
                hall=hall,
                price=float(price),
                language=language
            ))
        
        showtimes.sort(key=lambda x: x.start_time)
        
        return showtimes
    
    async def search_movies(self, keyword: str) -> List[Movie]:
        results = []
        keyword_lower = keyword.lower()
        
        for movie in self.mock_movies:
            if (keyword_lower in movie.name.lower() or
                keyword_lower in movie.director.lower() or
                any(keyword_lower in actor.lower() for actor in movie.actors)):
                results.append(movie)
        
        return results
    
    def format_schedule(self, schedule: CinemaSchedule) -> str:
        lines = [f"【{schedule.cinema_name}】"]
        lines.append(f"地址: {schedule.cinema_address}")
        lines.append(f"日期: {schedule.date}")
        lines.append("")
        lines.append("今日排片：")
        lines.append("-" * 40)
        
        current_movie = None
        for showtime in schedule.showtimes:
            if current_movie != showtime.movie.name:
                current_movie = showtime.movie.name
                lines.append("")
                lines.append(f"《{showtime.movie.name}》")
                lines.append(f"  评分: {showtime.movie.rating}分 | 时长: {showtime.movie.duration}分钟")
                lines.append(f"  类型: {'/'.join(showtime.movie.genres)}")
                lines.append(f"  导演: {showtime.movie.director}")
                lines.append("")
            
            lines.append(f"  {showtime.start_time}-{showtime.end_time}")
            lines.append(f"    {showtime.hall} | {showtime.language} | ¥{showtime.price:.0f}")
        
        lines.append("")
        lines.append("-" * 40)
        lines.append("提示：价格仅供参考，以影院实际票价为准")
        
        return "\n".join(lines)
    
    def format_movie_list(self, movies: List[Movie]) -> str:
        lines = ["正在热映："]
        lines.append("")
        
        for i, movie in enumerate(movies, 1):
            lines.append(f"{i}. 《{movie.name}》")
            lines.append(f"   评分: {movie.rating}分 | 时长: {movie.duration}分钟")
            lines.append(f"   类型: {'/'.join(movie.genres)}")
            lines.append(f"   导演: {movie.director}")
            lines.append(f"   主演: {', '.join(movie.actors[:3])}")
            lines.append("")
        
        return "\n".join(lines)
