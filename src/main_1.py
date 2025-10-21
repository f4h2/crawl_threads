import asyncio
import pytz
import logging
from datetime import datetime

from playwright_utils import init_playwright_async, close_playwright_async
from logger_config import setup_logging
from config import Config
from connection.mongoDB import MongoDBConnection
from utils import random_delay, get_accounts_and_keywords, get_total_pages
from utils import extract_post_data, extract_reply_data, save_json_to_file, human_like_hover, human_like_scroll, \
    push_data_to_kafka

setup_logging()
logger = logging.getLogger(__name__)
tz = pytz.timezone("Asia/Ho_Chi_Minh")



async def crawl_threads(page, keyword=None, account=None, max_posts=10):
    """Crawl posts từ feed"""
    all_posts = []
    posts_collected = 0
    graphql_responses_posts = []

    await page.goto('https://www.threads.net/', wait_until='domcontentloaded', timeout=60000)
    await random_delay(2, 6)

    async def handle_response_post(response):
        try:
            if 'graphql/query' in response.url and response.status == 200:
                if response.request.post_data:
                    request_body = response.request.post_data
                    # if 'BarcelonaFeedPaginationDirectQuery' in request_body or 'text_post_app_timeline' in request_body:
                    if any(q in request_body for q in [
                        'BarcelonaFeedPaginationDirectQuery',
                        'text_post_app_timeline',
                        'BarcelonaProfileThreadsTabRefetchableDirectQuery',
                        'BarcelonaSearchResultsRefetchableQuery'
                    ]):
                        response_data = await response.json()
                        # logger.info(f"GraphQL Response: {json.dumps(response_data, indent=2)}")
                        graphql_responses_posts.append(response_data)
        except Exception as e:
            logger.debug(f"Error: {e}")

    page.on('response', handle_response_post)

    try:
        if keyword:
            logger.info(f"Searching: {keyword}")
            await page.goto(f'https://www.threads.net/search?q={keyword}', wait_until='domcontentloaded', timeout=60000)
        elif account:
            account = account.lstrip('@')
            logger.info(f"Visiting: @{account}")
            await page.goto(f'https://www.threads.net/@{account}', wait_until='domcontentloaded', timeout=60000)
        else:
            logger.info("Loading feed...")
            await page.goto('https://www.threads.net/', wait_until='domcontentloaded', timeout=60000)

        await random_delay(2, 4)

        try:
            login_button = await page.wait_for_selector('button:has-text("Log in")', timeout=5000)
            if login_button:
                logger.warning("Need login - waiting 60 seconds...")
                await asyncio.sleep(60)
        except:
            logger.info("Already logged in")
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
            logger.info("→ Cuộn xong, tiếp tục...")

        await human_like_hover(page)
        await human_like_scroll(page, duration=3)
        await random_delay(1, 2)

        logger.info("Scrolling to load posts...")
        scroll_count = 0
        for i in range(3):
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
            await random_delay(3, 4.5)

        while posts_collected < max_posts and scroll_count < 25:
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
            await random_delay(2.5, 10)
            await human_like_scroll(page, duration=2)
            await human_like_hover(page)

            if graphql_responses_posts:
                for response_data in graphql_responses_posts:
                    # print(f"========== keyword : {keyword}")
                    # print(f"========== response_data: {response_data}")
                    try:
                        # feed_data = response_data.get('data', {}).get('feedData', {})
                        if keyword:
                            feed_data = response_data.get('data', {}).get('searchResults', {})
                            edges = feed_data.get('edges', [])

                            for edge in edges:
                                if posts_collected >= max_posts:
                                    break

                                node = edge.get('node', {})
                                post_data = extract_post_data(node, 0)

                                if post_data and post_data['docId'] not in [p['docId'] for p in all_posts]:
                                    all_posts.append(post_data)
                                    posts_collected += 1
                                    logger.info(f"✓ Post-account {posts_collected}")
                        elif account:
                            feed_data = response_data.get('data', {}).get('mediaData', {})
                            edges = feed_data.get('edges', [])

                            for edge in edges:
                                if posts_collected >= max_posts:
                                    break

                                node = edge.get('node', {})
                                post_data = extract_post_data(node, 1)

                                if post_data and post_data['docId'] not in [p['docId'] for p in all_posts]:
                                    all_posts.append(post_data)
                                    posts_collected += 1
                                    logger.info(f"✓ Post-account {posts_collected}")
                        else:
                            feed_data = response_data.get('data', {}).get('feedData', {})
                            edges = feed_data.get('edges', [])

                            for edge in edges:
                                if posts_collected >= max_posts:
                                    break

                                node = edge.get('node', {})
                                post_data = extract_post_data(node,2)

                                if post_data and post_data['docId'] not in [p['docId'] for p in all_posts]:
                                    all_posts.append(post_data)
                                    posts_collected += 1
                                    logger.info(f"✓ Post {posts_collected}")
                    except Exception as e:
                        logger.debug(f"Error: {e}")

                graphql_responses_posts.clear()

            scroll_count += 1
            await random_delay(0, 1)

        logger.info(f"Crawled {len(all_posts)} posts")

    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
    finally:
        try:
            page.remove_listener('response', handle_response_post)
        except:
            pass

    return all_posts


async def crawl_replies_graphql(page, post_link,doc_id, max_replies=30):
    all_replies = []
    graphql_responses = []

    async def handle_reply_response(response):
        try:
            if 'graphql/query' in response.url and response.status == 200:
                if response.request.post_data:
                    request_body = response.request.post_data
                    if 'BarcelonaPostPageRefetchableDirectQuery' in request_body:
                        response_data = await response.json()
                        graphql_responses.append(response_data)
                        logger.info(f"  ✓ GraphQL response captured")
        except Exception as e:
            logger.debug(f"Error: {e}")

    page.on('response', handle_reply_response)

    try:
        logger.info(f"[GraphQL Method] Loading: {post_link}")
        await page.goto(post_link, wait_until='domcontentloaded', timeout=60000)
        await random_delay(2, 4)
        await human_like_scroll(page, duration=2)
        await human_like_hover(page)

        logger.info("Scrolling to trigger GraphQL requests...")
        for i in range(3):
            await page.evaluate('window.scrollBy(0, 500)')
            await random_delay(5, 10)
            await human_like_scroll(page, duration=2)
            await human_like_hover(page)

        # Parse GraphQL responses
        logger.info(f"Processing {len(graphql_responses)} GraphQL responses...")
        for response_data in graphql_responses:
            try:
                # Tìm thread_items trong response
                data = response_data.get('data', {})

                # Cách 1: Từ xdt_api__v1__text_feed__media_id__replies__connection
                thread_data = data.get('xdt_api__v1__text_feed__media_id__replies__connection', {})
                edges = thread_data.get('edges', [])

                if not edges:
                    data_nested = data.get('data', {})
                    edges = data_nested.get('edges', [])

                logger.info(f"  Found {len(edges)} edges in response")

                for edge in edges:
                    if len(all_replies) >= max_replies:
                        break

                    node = edge.get('node', {})
                    reply_datas = extract_reply_data(node,doc_id)

                    if isinstance(reply_datas, list):
                        for reply_data in reply_datas:
                            if reply_data:
                                all_replies.append(reply_data)
                                logger.info(f"  ✓ Reply {len(all_replies)}: {reply_data.get('userName')}")
                    else:
                        if reply_datas:
                            all_replies.append(reply_datas)
                            logger.info(f"  ✓ Reply {len(all_replies)}: {reply_datas.get('userName')}")

            except Exception as e:
                logger.debug(f"Error parsing GraphQL: {e}")

    except Exception as e:
        logger.error(f"GraphQL Error: {e}", exc_info=True)

    finally:
        try:
            page.remove_listener('response', handle_reply_response)
        except:
            pass

    return all_replies


async def main():
    playwright, browser, context, playwright_page = await init_playwright_async(
        headless=False,
        slow_mo=100
    )
    all_posts = []

    try:
        logger.info("=" * 80)
        logger.info("THREADS CRAWLER ")
        logger.info("=" * 80)

        # Step 1: Crawl posts
        logger.info("\n[STEP 1] Crawling posts...")

        mongo_conn = MongoDBConnection()
        mongo_conn.connect()

        limit = 10
        total_pages = get_total_pages(mongo_conn, limit)

        for page_index in range(1, total_pages + 1):
            accounts, keywords = get_accounts_and_keywords(mongo_conn, page_index, limit)
            logger.info(f"Page {page_index}: {len(accounts)} accounts, {len(keywords)} keywords")

            if int(Config.TYPE_CRAWL) == 0:
                for keyword in keywords:
                    word = keyword["query"]
                    posts = await crawl_threads(page=playwright_page, keyword=word, max_posts=50)
                    all_posts.extend(posts)
            elif int(Config.TYPE_CRAWL) == 1:
                for account in accounts:
                    word = account["query"]
                    posts = await crawl_threads(page=playwright_page, account=word, max_posts=50)
                    all_posts.extend(posts)
            else:
                posts = await crawl_threads(page=playwright_page, max_posts=50)
                all_posts.extend(posts)

        if all_posts:
            logger.info(f"✓ Crawled {len(all_posts)} posts")
            push_data_to_kafka("vnsocial_indexing_crawl_threads",all_posts)
            # save_json_to_file(all_posts, "posts")

            logger.info("\nCrawling replies...")

            results = {
                "graphql": []
            }

            for idx, post in enumerate(all_posts):
                if post['numComments'] > 10:
                    logger.info(f"\n--- Post {idx + 1} ({post['numComments']} comments) ---")
                    logger.info(f"URL: {post['postLink']}")

                    logger.info("\nMethod : GraphQL")
                    graphql_replies = await crawl_replies_graphql(
                        page=playwright_page,
                        post_link=post['postLink'],
                        doc_id=post["docId"],
                        max_replies=30
                    )

                    push_data_to_kafka("vnsocial_indexing_crawl_threads_comment", graphql_replies)
                    results["graphql"].extend(graphql_replies)
                    logger.info(f"GraphQL Result: {len(graphql_replies)} replies\n")

                    await random_delay(40, 60)

            # Save results
            if results["graphql"]:
                # save_json_to_file(results["graphql"], "replies_graphql")
                logger.info(f"✓ GraphQL replies saved: {len(results['graphql'])}")

            # Comparison
            logger.info("\n" + "=" * 80)
            logger.info("=" * 80)
            logger.info(f"GraphQL Method: {len(results['graphql'])} replies")
            logger.info("=" * 80)

    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)

    finally:
        await close_playwright_async(playwright, browser)

async def run_periodic_job():
    while True:
        logger.info(f"Starting crawl job at {datetime.now(tz).strftime('%Y-%m-%d %H:%M:%S')}")
        await main()  # Chạy job crawl
        logger.info("Job completed, waiting for next run in 1 hour...")
        await asyncio.sleep(10800)  # Chờ 1 giờ (3600 giây)

if __name__ == "__main__":
    asyncio.run(run_periodic_job())