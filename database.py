import random, asyncpg

class Database:
    def __init__(self):
        self.pool = None

    async def connect(self):
        url = "postgresql://neondb_owner:npg_5dE8aSlwkgDv@ep-patient-pine-bda1f7n5-pooler.c-8.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require".split("?")[0]
        self.pool = await asyncpg.create_pool(url, ssl="require")
        async with self.pool.acquire() as c:
            await c.execute("""
                CREATE TABLE IF NOT EXISTS users (user_id BIGINT PRIMARY KEY, joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE IF NOT EXISTS movies (
                    code INT PRIMARY KEY, is_serial BOOLEAN DEFAULT FALSE, file_id TEXT,
                    title TEXT, description TEXT, genre TEXT, year TEXT, quality TEXT, views INT DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS episodes (
                    movie_code INT REFERENCES movies(code) ON DELETE CASCADE,
                    episode_num INT, file_id TEXT, PRIMARY KEY (movie_code, episode_num)
                );
                CREATE TABLE IF NOT EXISTS channels (channel_id BIGINT PRIMARY KEY, title TEXT, invite_link TEXT);
            """)

    async def add_user(self, uid: int):
        async with self.pool.acquire() as c:
            await c.execute("INSERT INTO users (user_id) VALUES ($1) ON CONFLICT DO NOTHING", uid)

    async def get_users(self):
        async with self.pool.acquire() as c:
            return [r["user_id"] for r in await c.fetch("SELECT user_id FROM users")]

    async def stats(self):
        async with self.pool.acquire() as c:
            u = await c.fetchval("SELECT COUNT(*) FROM users")
            t = await c.fetchval("SELECT COUNT(*) FROM users WHERE DATE(joined_at)=CURRENT_DATE")
            m = await c.fetchval("SELECT COUNT(*) FROM movies")
            return u, t, m

    async def free_code(self) -> int:
        async with self.pool.acquire() as c:
            while True:
                code = random.randint(100, 9999)
                if not await c.fetchval("SELECT 1 FROM movies WHERE code=$1", code):
                    return code

    async def code_exists(self, code: int) -> bool:
        async with self.pool.acquire() as c:
            return bool(await c.fetchval("SELECT 1 FROM movies WHERE code=$1", code))

    async def add_movie(self, code, is_serial, file_id, title, desc, genre, year, quality):
        async with self.pool.acquire() as c:
            await c.execute(
                "INSERT INTO movies VALUES ($1,$2,$3,$4,$5,$6,$7,$8,0)",
                code, is_serial, file_id, title, desc, genre, year, quality
            )

    async def add_ep(self, code: int, num: int, fid: str):
        async with self.pool.acquire() as c:
            await c.execute(
                "INSERT INTO episodes VALUES ($1,$2,$3) ON CONFLICT (movie_code, episode_num) DO UPDATE SET file_id=$3",
                code, num, fid
            )

    async def get_movie(self, code: int, inc: bool = True):
        async with self.pool.acquire() as c:
            m = await c.fetchrow("SELECT * FROM movies WHERE code=$1", code)
            if m and inc:
                await c.execute("UPDATE movies SET views=views+1 WHERE code=$1", code)
            return m

    async def get_eps(self, code: int):
        async with self.pool.acquire() as c:
            return await c.fetch("SELECT episode_num, file_id FROM episodes WHERE movie_code=$1 ORDER BY episode_num", code)

    async def update_field(self, code: int, field: str, val: str):
        if field in {"title", "description", "genre", "year", "quality"}:
            async with self.pool.acquire() as c:
                await c.execute(f"UPDATE movies SET {field}=$1 WHERE code=$2", val, code)

    async def search(self, q: str):
        async with self.pool.acquire() as c:
            return await c.fetch("SELECT code, title, year, is_serial FROM movies WHERE title ILIKE $1 LIMIT 10", f"%{q}%")

    async def random_movie(self):
        async with self.pool.acquire() as c:
            return await c.fetchrow("SELECT * FROM movies ORDER BY RANDOM() LIMIT 1")

    async def top_movies(self):
        async with self.pool.acquire() as c:
            return await c.fetch("SELECT code, title, views, is_serial FROM movies ORDER BY views DESC LIMIT 10")

    async def del_movie(self, code: int) -> bool:
        async with self.pool.acquire() as c:
            return (await c.execute("DELETE FROM movies WHERE code=$1", code)) == "DELETE 1"

    async def add_ch(self, cid: int, title: str, link: str):
        async with self.pool.acquire() as c:
            await c.execute("INSERT INTO channels VALUES ($1,$2,$3) ON CONFLICT (channel_id) DO UPDATE SET title=$2, invite_link=$3", cid, title, link)

    async def get_chs(self):
        async with self.pool.acquire() as c:
            return await c.fetch("SELECT * FROM channels")

    async def del_ch(self, cid: int):
        async with self.pool.acquire() as c:
            await c.execute("DELETE FROM channels WHERE channel_id=$1", cid)

db = Database()
