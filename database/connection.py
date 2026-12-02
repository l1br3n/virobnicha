import aiomysql
from config import DB_CONFIG


async def create_pool():
    return await aiomysql.create_pool(
        host=DB_CONFIG["host"],
        port=DB_CONFIG["port"],
        user=DB_CONFIG["user"],
        password=DB_CONFIG["password"],
        db=DB_CONFIG["db"],
        charset=DB_CONFIG["charset"],
        autocommit=False,
        cursorclass=aiomysql.DictCursor,
    )


async def close_pool(pool):
    if pool is not None:
        pool.close()
        await pool.wait_closed()
