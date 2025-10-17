import asyncio
from playwright.async_api import async_playwright
import logging
from pathlib import Path
from playwright_stealth import stealth_async


from logger_config import setup_logging
from src.playwright_stealth_inject import _inject_complete_stealth

# Thiết lập logging
setup_logging()
logger = logging.getLogger("playwright_utils")

async def init_playwright_async(headless=True, slow_mo=50, proxy=None, user_data_dir="user_data"):
    """
    Khởi tạo Playwright instance bất đồng bộ.

    Args:
        headless (bool): Chạy ở chế độ headless hay không.
        slow_mo (int): Độ trễ cho mỗi hành động (ms).
        proxy (dict): Cấu hình proxy, ví dụ: {'server': 'http://proxy:port', 'username': 'user', 'password': 'pass'}.
        user_data_dir (str): Thư mục lưu trữ dữ liệu người dùng.

    Returns:
        playwright: Instance Playwright.
        browser: Browser instance.
        context: BrowserContext instance.
        page: Page instance mặc định.
    """
    try:
        playwright = await async_playwright().start()
        args = [
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-setuid-sandbox",
            "--disable-dev-shm-usage",
            "--disable-extensions",
            "--disable-infobars",
            "--disable-default-apps",
            "--disable-sync",
            "--disable-backgrounding-occluded-windows",
            "--disable-renderer-backgrounding",
            "--no-default-browser-check",
            "--no-first-run",
            "--exclude-switches=enable-automation",
        ]
        if proxy:
            args.append(f"--proxy-server=http://{proxy['server']}")

        user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        args.append(f"--user-agent={user_agent}")

        browser = await playwright.chromium.launch_persistent_context(
            user_data_dir=str(user_data_dir),
            # user_data_dir="/home/loc/my_playwright_profiles/account1",
            channel="chrome",
            headless=headless,
            viewport={'width': 1920, 'height': 1080},
            locale="vi-VN",
            timezone_id="Asia/Ho_Chi_Minh",
            permissions=["geolocation"],
            args=args,
            ignore_default_args=[
                "--enable-automation",
                "--enable-blink-features=AutomationControlled",
            ],
            slow_mo=slow_mo,
        )
        context = browser
        page = await context.new_page()

        # await stealth_async(page)
        #
        # await _inject_complete_stealth(page, "")

        logger.info("Playwright async instance đã được khởi tạo.")
        return playwright, browser, context, page
    except Exception as e:
        logger.error(f"Lỗi khởi tạo Playwright: {e}")
        raise

async def close_playwright_async(playwright, browser=None, context=None):
    """
    Đóng Playwright instance bất đồng bộ một cách an toàn.
    """
    try:
        if context:
            await context.close()
        if browser:
            await browser.close()
        if playwright:
            await playwright.stop()
        logger.info("Playwright async instance đã được đóng.")
    except Exception as e:
        logger.error(f"Lỗi khi đóng Playwright: {e}")
        raise

async def mimic_human_behavior(page, scroll_duration=10):
    """
    Mô phỏng hành vi người dùng: di chuyển chuột và cuộn trang.

    Args:
        page: Playwright page instance.
        scroll_duration (int): Thời gian cuộn trang (giây).
    """
    import random
    # Mô phỏng di chuyển chuột
    for _ in range(5):
        await page.mouse.move(
            random.randint(0, 1920),
            random.randint(0, 1080),
            steps=random.randint(5, 15),
        )
        await asyncio.sleep(random.uniform(0.2, 0.5))

    # Mô phỏng cuộn trang
    start_time = asyncio.get_event_loop().time()
    while (asyncio.get_event_loop().time() - start_time) < scroll_duration:
        scroll_distance = random.randint(300, 800)
        await page.mouse.wheel(0, scroll_distance)
        await asyncio.sleep(random.uniform(0.5, 2.5))
    logger.info("Đã mô phỏng hành vi người dùng.")