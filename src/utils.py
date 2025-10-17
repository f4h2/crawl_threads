import json
import logging
import os
import random
import asyncio
from datetime import datetime

import pytz
import jmespath

from logger_config import setup_logging
from src.connection.kafkaConnection import KafkaConnection

setup_logging()
logger = logging.getLogger("utils")



async def mimic_human_behavior(page, scroll_duration=3):
    # Scroll ngẫu nhiên
    for _ in range(random.randint(1, 3)):  # 1-3 lần scroll nhỏ
        await page.evaluate('window.scrollBy(0, window.innerHeight * 0.5)')  # Scroll nửa màn hình
        await asyncio.sleep(random.uniform(0.5, 1.5))  # Delay nhỏ

    # Thêm di chuột ngẫu nhiên (không tốn thời gian: chỉ 1-2 move)
    viewport = await page.viewport_size
    width, height = viewport['width'], viewport['height']

    for _ in range(random.randint(2, 4)):  # 2-4 move chuột
        x = random.randint(100, width - 100)  # Tránh biên
        y = random.randint(100, height - 100)
        await page.mouse.move(x, y, steps=random.randint(5, 10))  # Move mượt với steps
        await asyncio.sleep(random.uniform(0.2, 0.5))  # Delay rất nhỏ (0.2-0.5s)

    # Optional: Simulate hover over a random element (nếu muốn giống hơn)
    try:
        elements = await page.query_selector_all('div')  # Hoặc selector cụ thể như posts
        if elements:
            random_element = random.choice(elements)
            await random_element.hover()
            await asyncio.sleep(random.uniform(0.5, 1))
    except:
        pass


tz = pytz.timezone("Asia/Ho_Chi_Minh")

def extract_post_data(post_node, x):
    """
    Trích xuất dữ liệu từ một post node của Threads API

    Args:
        post_node: Node dữ liệu từ GraphQL response

    Returns:
        dict: Dữ liệu post đã được format
    """
    try:
        thread_items = []

        # Lấy thông tin cơ bản từ thread_items
        if x==0:
            thread_items = post_node.get("thread",{}).get('thread_items', [])
        elif x==1:
            thread_items = post_node.get('thread_items', [])
        elif x==2:
            thread_items = post_node.get('text_post_app_thread', {}).get('thread_items', [])

        if not thread_items:
            return None

        post = thread_items[0].get('post', {})
        user = post.get('user', {})
        text_post_info = post.get('text_post_app_info', {})

        # Lấy thông tin user
        user_id = user.get('pk', '')
        username = user.get('username', '')
        full_name = user.get('full_name', '')

        # Lấy post ID và tạo link
        post_pk = post.get('pk', '')
        post_code = post.get('code', '')
        post_link = f"https://www.threads.net/@{username}/post/{post_code}" if post_code else ""

        # Lấy nội dung text
        text_fragments = text_post_info.get('text_fragments', {}).get('fragments', [])
        content = ""
        for fragment in text_fragments:
            if fragment.get('fragment_type') == 'plaintext':
                content += fragment.get('plaintext', '')
            elif fragment.get('fragment_type') == 'mention':
                content += fragment.get('plaintext', '')

        # Lấy caption (title)
        caption_data = post.get('caption', {})
        title = caption_data.get('text', '') if caption_data else content[:100]

        # Lấy hình ảnh
        pictures = []
        image_versions = post.get('image_versions2', {}).get('candidates', [])
        if image_versions:
            # Lấy ảnh có resolution cao nhất
            pictures.append(image_versions[0].get('url', ''))

        # Lấy video nếu có
        video_versions = post.get('video_versions', [])
        if video_versions:
            pictures.append(video_versions[0].get('url', ''))

        # Lấy thống kê tương tác
        likes = post.get('like_count', 0)
        num_comments = text_post_info.get('direct_reply_count', 0)
        num_reposts = text_post_info.get('repost_count', 0)
        num_quotes = text_post_info.get('quote_count', 0)
        num_views = 0  # Threads API không trả về views trong feed

        # Lấy thời gian tạo post
        taken_at = post.get('taken_at', 0)
        create_date = (
            datetime.fromtimestamp(taken_at, tz).isoformat()
            if taken_at
            else datetime.now(tz).isoformat()
        )
        # Lấy tag header (nếu có)
        tag_header = text_post_info.get('tag_header', {})
        tags = tag_header.get('display_name', '') if tag_header else ""

        # Tạo result theo format yêu cầu
        result = {
            "source": "threads",
            "docType": "threads",
            "type": "threads",
            "userId": user_id,
            "userName": username,
            "sourceId": post_pk,
            "sourceName": full_name,
            "collectDate": datetime.now(tz).isoformat(),
            "createDate": create_date,
            "postLink": post_link,
            "domain": "threads.com",
            "pictures": pictures,
            "title": title,
            "description": "",
            "tags": tags,
            "content": content,
            "logoLink": user.get('profile_pic_url', ''),
            "provinces": [],
            "categories": [],
            "link": post_link,
            "numLikes": likes,
            "numDislikes": 0,
            "numComments": num_comments,
            "numShares": num_reposts + num_quotes,
            "numViews": num_views,
            "reactions": {
                "likes": likes,
                "reposts": num_reposts,
                "quotes": num_quotes
            },
            "docId": post_pk,
            "postId": "",
            "fromCrawler": "threads_crawler_v1"
        }

        return result

    except Exception as e:
        logger.error(f"Lỗi khi trích xuất dữ liệu post: {e}")
        return None


def extract_reply_data(node: dict, main_post_pk: str) -> list:
    """
    Trích xuất dữ liệu replies từ node của response GraphQL Threads.net.

    Args:
        node (dict): Node từ response chứa thread_items (post chính và replies).

    Returns:
        list: Danh sách các replies theo format yêu cầu.
    """
    results = []
    try:
        # Lấy thread_items từ node
        thread_items = node.get('thread_items', [])
        if not thread_items:
            return results

        for item in thread_items:
            post = item.get('post', {})
            user = post.get('user', {})
            text_post_app_info = post.get('text_post_app_info', {})

            # Trích xuất các trường cần thiết
            user_id = user.get('id', '')
            username = user.get('username', '')
            full_name = user.get('full_name', '')
            content = post.get('caption', {}).get('text', '')
            taken_at = post.get('taken_at')
            create_date = (
                datetime.fromtimestamp(taken_at, tz).isoformat()
                if taken_at
                else datetime.now(tz).isoformat()
            )
            post_link = f"https://www.threads.net/@{username}/post/{post.get('code', '')}"
            pictures = jmespath.search('carousel_media[].image_versions2.candidates[1].url', post) or []
            videos = jmespath.search('video_versions[].url', post) or []
            likes = post.get('like_count', 0)
            num_comments = text_post_app_info.get('direct_reply_count', 0)
            num_reposts = text_post_app_info.get('repost_count', 0)
            num_quotes = text_post_app_info.get('quote_count', 0)
            num_shares = num_reposts + num_quotes
            num_views = 0
            tags = []
            title = content[:50] + '...' if len(content) > 50 else content  # Title là content cắt ngắn
            post_id = post.get('pk', '')  # postId là pk của reply

            result = {
                "source": "threads",
                "docType": "threads",
                "type": "threads_comment",
                "userId": user_id,
                "userName": username,
                "sourceId": post_id,
                "sourceName": full_name,
                "collectDate": datetime.now(tz).isoformat(),
                "createDate": create_date,
                "postLink": post_link,
                "domain": "threads.net",
                "pictures": pictures if pictures else videos,
                "title": title,
                "description": "",
                "tags": tags,
                "content": content,
                "logoLink": user.get('profile_pic_url', ''),
                "provinces": [],
                "categories": [],
                "link": post_link,
                "numLikes": likes,
                "numDislikes": 0,
                "numComments": num_comments,
                "numShares": num_shares,
                "numViews": num_views,
                "reactions": {
                    "likes": likes,
                    "reposts": num_reposts,
                    "quotes": num_quotes
                },
                "docId": main_post_pk,
                "postId": post_id,
                "fromCrawler": "threads_crawler_v1"
            }

            results.append(result)

    except Exception as e:
        logger.error(f"Lỗi khi trích xuất reply data: {e}")

    return results


def save_json_to_file(data, filename=None, output_dir="data"):
    """
    Lưu dữ liệu JSON vào file (đồng bộ, bình thường).

    Args:
        data (list | dict): Dữ liệu cần lưu (ví dụ: danh sách posts).
        filename (str, optional): Tên file. Nếu không có, sẽ tự tạo theo timestamp.
        output_dir (str, optional): Thư mục lưu file. Mặc định là "data".
    """
    try:
        os.makedirs(output_dir, exist_ok=True)

        # Tạo tên file mặc định nếu không truyền vào
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"threads_posts_{timestamp}.json"

        filepath = os.path.join(output_dir, filename)

        # Ghi file JSON bình thường
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        print(f"✅ Đã lưu dữ liệu JSON vào: {filepath}")
        return filepath

    except Exception as e:
        print(f"❌ Lỗi khi lưu file JSON: {e}")
        return None


async def human_like_hover(page, selector=None, duration=1.5):
    """
    Di chuột giả lập như người thật, có thể hover selector hoặc ngẫu nhiên trên trang.
    """
    try:
        viewport = page.viewport_size
        if not viewport:
            return

        width, height = viewport['width'], viewport['height']
        steps = random.randint(5, 12)

        if selector:
            element = await page.query_selector(selector)
            if not element:
                return
            box = await element.bounding_box()
            if not box:
                return

            x_end = box["x"] + box["width"] / 2
            y_end = box["y"] + box["height"] / 2
        else:
            # Di ngẫu nhiên trong vùng hiển thị
            x_end = random.randint(100, width - 100)
            y_end = random.randint(100, height - 100)

        # Lấy vị trí bắt đầu ngẫu nhiên
        x_start = random.randint(0, width)
        y_start = random.randint(0, height)

        for i in range(steps):
            x = x_start + (x_end - x_start) * (i / steps)
            y = y_start + (y_end - y_start) * (i / steps)
            await page.mouse.move(x, y)
            await asyncio.sleep(duration / steps)

        await asyncio.sleep(random.uniform(0.3, 0.8))
    except Exception as e:
        print(f"[hover] Error: {e}")


async def random_delay(min_sec=1, max_sec=3):
    """Delay ngẫu nhiên"""
    delay = random.uniform(min_sec, max_sec)
    await asyncio.sleep(delay)


async def human_like_scroll(page, duration=5):
    """Cuộn giống con người"""
    start_time = asyncio.get_event_loop().time()
    while (asyncio.get_event_loop().time() - start_time) < duration:
        await page.mouse.move(
            random.randint(100, 1800),
            random.randint(200, 900),
            steps=random.randint(10, 20)
        )
        await asyncio.sleep(random.uniform(0.2, 0.5))
        await page.mouse.wheel(0, random.randint(200, 600))
        await asyncio.sleep(random.uniform(0.8, 2.5))


def push_data_to_kafka(topic, datas):
    try:
        kafka = KafkaConnection()
        producer = kafka.get_producer()

        for doc in datas:
            print(f"=============== doc : {doc}")
            # producer.send("vnsocial_indexing_crawl_youtube_comment", value=doc)
            producer.send(topic, value=doc)

        producer.flush()
    except Exception as e:
        logger.error(f"Kafka push error: {e}")


def get_accounts_and_keywords(mongo_conn, page, limit: int = 10):
    try:
        client = mongo_conn.get_client()
        db = client["threads_crawler"]
        skip = (page - 1) * limit
        # lấy dữ liệu từ collection account
        accounts_cursor = db.accounts.find().skip(skip).limit(limit)
        accounts = list(accounts_cursor)

        # lấy dữ liệu từ collection key_word
        keywords_cursor = db.keywords.find().skip(skip).limit(limit)
        keywords = list(keywords_cursor)

        return accounts, keywords

    except Exception as e:
        logger.error(
            "Error in get_accounts_and_keywords | page=%s, limit=%s | error=%s",
            page, limit, str(e),
            exc_info=True
        )
        return [], []


def get_total_pages(mongo_conn, limit=10):
    client = mongo_conn.get_client()
    db = client["threads_crawler"]
    total_accounts = db.accounts.count_documents({})
    total_keywords = db.keywords.count_documents({})
    total_pages = max(
        (total_accounts + limit - 1) // limit,
        (total_keywords + limit - 1) // limit
    )
    return total_pages