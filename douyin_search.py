from DrissionPage import ChromiumPage
import re
import json
import requests
import os
import csv
from datetime import datetime
import time
import pickle

def extract_aweme_ids_from_json(json_data):
    """
    从JSON数据中提取aweme_id，支持两种格式
    """
    aweme_ids = []

    try:
        if isinstance(json_data, str):
            data = json.loads(json_data)
        else:
            data = json_data

        # 递归搜索所有的aweme_id
        def find_aweme_ids(obj):
            if isinstance(obj, dict):
                if 'aweme_id' in obj:
                    aweme_ids.append(obj['aweme_id'])
                for value in obj.values():
                    find_aweme_ids(value)
            elif isinstance(obj, list):
                for item in obj:
                    find_aweme_ids(item)

        find_aweme_ids(data)

    except Exception as e:
        print(f"JSON解析出错，使用正则表达式备选方案: {e}")
        # 如果JSON解析失败，回退到正则表达式
        aweme_ids = re.findall(r'"aweme_id":\s*"(\d+)"', str(json_data))

    return aweme_ids

def get_today_date():
    """获取今天的日期字符串，格式：YYYYMMDD"""
    return datetime.now().strftime("%Y%m%d")

def get_log_filename():
    """获取按日期命名的日志文件名"""
    today = get_today_date()
    return f"douyin_download_{today}.csv"

def get_progress_filename():
    """获取进度文件名"""
    today = get_today_date()
    return f"douyin_progress_{today}.pkl"

def get_global_downloaded_filename():
    """获取全局已下载视频记录文件名"""
    today = get_today_date()
    return f"douyin_global_downloaded_{today}.pkl"

def load_global_downloaded_videos():
    """加载全局已下载的视频ID列表"""
    global_file = get_global_downloaded_filename()
    if os.path.exists(global_file):
        try:
            with open(global_file, 'rb') as f:
                return pickle.load(f)
        except Exception as e:
            print(f"加载全局下载记录时出错: {e}")
    return []

def save_global_downloaded_videos(downloaded_videos):
    """保存全局已下载的视频ID列表"""
    global_file = get_global_downloaded_filename()
    try:
        with open(global_file, 'wb') as f:
            pickle.dump(downloaded_videos, f)
    except Exception as e:
        print(f"保存全局下载记录时出错: {e}")

def add_to_global_downloaded(video_id):
    """添加视频ID到全局已下载列表"""
    global_downloaded = load_global_downloaded_videos()
    if video_id not in global_downloaded:
        global_downloaded.append(video_id)
        save_global_downloaded_videos(global_downloaded)
        return True
    return False

def save_progress(keyword, downloaded_videos, collected_aweme_ids):
    """保存下载进度"""
    progress_file = get_progress_filename()
    progress_data = {
        'keyword': keyword,
        'downloaded_videos': downloaded_videos,
        'collected_aweme_ids': collected_aweme_ids,
        'last_update': datetime.now().isoformat()
    }
    try:
        with open(progress_file, 'wb') as f:
            pickle.dump(progress_data, f)
        print(f"进度已保存到 {progress_file}")
    except Exception as e:
        print(f"保存进度时发生错误: {e}")

def load_progress(keyword):
    """加载下载进度"""
    progress_file = get_progress_filename()
    if os.path.exists(progress_file):
        try:
            with open(progress_file, 'rb') as f:
                progress_data = pickle.load(f)
            if progress_data.get('keyword') == keyword:
                print(f"找到关键词 '{keyword}' 的进度记录")
                print(f"已下载: {len(progress_data.get('downloaded_videos', []))} 个视频")
                print(f"已收集: {len(progress_data.get('collected_aweme_ids', []))} 个视频ID")
                return progress_data.get('downloaded_videos', []), progress_data.get('collected_aweme_ids', [])
            else:
                print(f"进度文件中的关键词 '{progress_data.get('keyword')}' 与当前关键词 '{keyword}' 不匹配")
        except Exception as e:
            print(f"加载进度时发生错误: {e}")
    return [], []

LOG_FIELD_NAMES = ["下载时间", "热榜话题", "视频标题", "视频链接"]

def ensure_log_file_exists():
    """检查日志文件是否存在，如果不存在则创建并写入表头"""
    log_filename = get_log_filename()
    if not os.path.exists(log_filename):
        try:
            with open(log_filename, 'w', newline='', encoding='utf-8-sig') as csvfile: # utf-8-sig 确保Excel正确显示中文
                writer = csv.DictWriter(csvfile, fieldnames=LOG_FIELD_NAMES)
                writer.writeheader()
                print(f"日志文件 {log_filename} 已创建并写入表头。")
        except IOError as e:
            print(f"创建日志文件 {log_filename} 时发生错误: {e}")

def log_to_csv(search_keyword, video_title, video_page_url):
    """将下载信息记录到CSV文件"""
    ensure_log_file_exists() # 确保文件和表头存在
    log_filename = get_log_filename()
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(log_filename, 'a', newline='', encoding='utf-8-sig') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=LOG_FIELD_NAMES)
            writer.writerow({
                LOG_FIELD_NAMES[0]: current_time,
                LOG_FIELD_NAMES[1]: search_keyword,
                LOG_FIELD_NAMES[2]: video_title,
                LOG_FIELD_NAMES[3]: video_page_url
            })
        print(f"已记录到 {log_filename}: 时间='{current_time}', 话题='{search_keyword}', 标题='{video_title}', 链接='{video_page_url}'")
    except IOError as e:
        print(f"写入日志 {log_filename} 时发生错误: {e}")

def sanitize_filename(filename):
    filename = str(filename)
    filename = filename.replace('\\n', '_').replace('\\r', '')
    filename = re.sub(r'[\\\\/*?:\"<>|]', "", filename)
    filename = filename.replace(" ", "_")
    return filename[:100]

def download_douyin_video(video_id: str, current_search_keyword: str):
    print(f"开始为关键词 '{current_search_keyword}' 处理 VID: {video_id}")
    page = None
    downloaded_file_path_internal = None
    video_title_for_log = "未知标题"
    original_video_page_url = f'https://open.douyin.com/player/video?vid={video_id}'

    try:
        page = ChromiumPage()
        page.set.timeouts(page_load=15, script=15)

        target_api = 'aweme/v1/web/aweme/detail'
        page.listen.start(target_api)

        video_url = f'https://open.douyin.com/player/video?vid={video_id}'
        print(f"正在访问: {video_url}")
        page.get(video_url)

        fallback_page_title = page.title
        print(f"备用网页标题: {fallback_page_title}")

        print(f"正在监听 {target_api}...")
        try:
            packet = page.listen.wait(timeout=20)
        except Exception as e:
            print(f"监听网络请求时发生错误: {e}")
            packet = None

        if packet and packet.response and packet.response.body:
            data = packet.response.body
            
            # 修改下载链接提取逻辑
            download_url = None
            url_list = data.get('aweme_detail', {}).get('video', {}).get('download_addr', {}).get('url_list', [])
            
            if url_list:
                # 优先选择包含 aweme/v1/play 的链接
                for url_item in url_list:
                    if isinstance(url_item, str) and 'aweme/v1/play' in url_item:
                        download_url = url_item
                        print(f"优先选择包含 'aweme/v1/play' 的下载链接: {download_url}")
                        break
                
                # 如果没有找到特定链接，且列表不为空，则默认使用第一个
                if not download_url and url_list:
                    download_url = url_list[0]
                    print(f"未找到含 'aweme/v1/play' 的链接，使用列表中的第一个: {download_url}")
            else:
                print("API响应中的 url_list 为空或不存在。")
            
            video_title_from_api = data.get('aweme_detail', {}).get('desc')
            if video_title_from_api:
                print(f"从API获取的视频标题: {video_title_from_api}")
                safe_title = sanitize_filename(video_title_from_api)
                video_title_for_log = video_title_from_api
            else:
                print("API中未找到desc字段，使用备用网页标题。")
                safe_title = sanitize_filename(fallback_page_title)
                video_title_for_log = fallback_page_title
            
            download_filename = f"{safe_title}.mp4"
            # 按日期组织视频文件
            today = get_today_date()
            videos_directory = os.path.join("douyin_videos", today)
            current_script_directory = os.path.dirname(os.path.abspath(__file__)) if '__file__' in locals() else os.getcwd()
            # 确保按日期的视频目录存在
            videos_path = os.path.join(current_script_directory, videos_directory)
            if not os.path.exists(videos_path):
                try:
                    os.makedirs(videos_path)
                    print(f"已创建按日期的目录: {videos_path}")
                except OSError as e:
                    print(f"创建目录 {videos_path} 失败: {e}. 将尝试保存在当前目录。")
                    videos_path = current_script_directory # 如果创建失败，则退回到当前目录
            
            download_path = os.path.join(videos_path, download_filename)
            print(f"最终文件名: {download_filename}")
            print(f"保存路径: {download_path}")
            
            if download_url:
                # 尝试去除水印参数
                if "watermark=1" in download_url:
                    download_url_processed = download_url.replace("watermark=1", "watermark=0")
                    #print(f"去水印尝试: URL从 '{download_url}' 修改为 '{download_url_processed}'")
                else:
                    download_url_processed = download_url
                
                print(f"最终用于下载的链接: {download_url_processed}")
                print(f"开始下载视频到: {download_path}")
                try:
                    headers = {
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                        'Referer': video_url # 使用原始播放页URL作为Referer
                    }
                    response = requests.get(download_url_processed, stream=True, headers=headers, timeout=30)
                    response.raise_for_status()
                    with open(download_path, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            f.write(chunk)
                    print(f"视频下载完成: {download_path}")
                    downloaded_file_path_internal = download_path
                    # 在视频下载成功后记录到CSV
                    log_to_csv(current_search_keyword, video_title_for_log, original_video_page_url)
                    return download_path
                except requests.exceptions.RequestException as e:
                    print(f"下载视频时发生错误 (VID: {video_id}): {e}")
                except IOError as e:
                    print(f"保存视频文件时发生错误 (VID: {video_id}): {e}")
            else:
                print(f"无法在 JSON 响应中找到视频下载链接 (VID: {video_id})。")
                try:
                    print("部分响应体:")
                    print(json.dumps(data, indent=2, ensure_ascii=False)[:500] + "...")
                except TypeError:
                     print(str(data)[:500] + "...")
        else:
            print(f"未能捕获到目标网络请求的数据包 (VID: {video_id})。可能是页面加载问题或监听超时。")

    except Exception as e:
        print(f"处理 VID {video_id} 时发生意外错误: {e}")
    return None

def scroll_and_collect_video_ids(search_url, current_keyword_for_log: str, max_videos=84):
    """
    使用 DrissionPage 打开指定的抖音搜索URL，通过滚动页面收集足够的视频ID
    """
    print(f"开始为关键词 '{current_keyword_for_log}' 收集视频ID，目标: {max_videos} 个")

    page = ChromiumPage()

    # 同时监听两个API端点
    initial_api = 'aweme/v1/web/search/item'  # 首次搜索
    scroll_api = 'aweme/v1/web/search/item'   # 滚动加载

    print(f"开始监听抖音搜索API:")
    print(f"  - 首次搜索: {initial_api}")
    print(f"  - 滚动加载: {scroll_api}")

    page.listen.start(initial_api)
    page.listen.start(scroll_api)

    print(f"正在打开搜索页面: {search_url}")
    page.get(search_url)

    # 等待页面加载
    time.sleep(5)
    print("页面加载完成，暂停5秒...")
    time.sleep(5)

    # 点击筛选按钮
    print("正在查找并点击筛选按钮...")
    try:
        # 查找所有包含"筛选"文本的span元素
        filter_spans = page.eles('tag:span', timeout=10)
        filter_candidates = []
        
        # 先收集所有包含"筛选"的span元素
        for span in filter_spans:
            if span.text and "筛选" in span.text:
                filter_candidates.append(span)
                print(f"找到包含'筛选'的span: 文本='{span.text}', class='{span.attr('class')}', id='{span.attr('id')}'")
        
        print(f"总共找到 {len(filter_candidates)} 个包含'筛选'的span元素")
        
        filter_clicked = False
        for i, span in enumerate(filter_candidates):
            print(f"尝试点击第 {i+1} 个筛选元素...")
            try:
                span.click()
                print("✓ 筛选按钮点击成功")
                filter_clicked = True
                time.sleep(3)  # 增加等待时间，让弹出层完全加载
                
                # 检查是否有弹出层出现并点击"1分钟以下"选项
                print("检查是否有筛选弹出层出现...")
                time.sleep(1)  # 等待弹出层完全加载
                
                try:
                    # 查找包含"1分钟以下"文本的元素
                    duration_options = page.eles('tag:span', timeout=5)
                    duration_clicked = False
                    
                    for option in duration_options:
                        if option.text and "1分钟以下" in option.text:
                            print(f"找到时长选项: {option.text}")
                            try:
                                option.click()
                                print("✓ 成功点击'1分钟以下'选项")
                                duration_clicked = True
                                time.sleep(2)  # 等待筛选生效
                                break
                            except Exception as e:
                                print(f"点击时长选项时出错: {e}")
                                continue
                    
                    if not duration_clicked:
                        print("⚠️  未找到'1分钟以下'选项，尝试再次点击筛选按钮...")
                        # 再次点击筛选按钮
                        try:
                            span.click()
                            print("✓ 再次点击筛选按钮成功")
                            time.sleep(1)  # 等待弹出层重新加载
                            
                            # 重新查找时长选项
                            duration_options = page.eles('tag:span', timeout=5)
                            for option in duration_options:
                                if option.text and "1分钟以下" in option.text:
                                    print(f"重新找到时长选项: {option.text}")
                                    try:
                                        option.click()
                                        print("✓ 成功点击'1分钟以下'选项")
                                        duration_clicked = True
                                        time.sleep(2)  # 等待筛选生效
                                        break
                                    except Exception as e:
                                        print(f"点击时长选项时出错: {e}")
                                        continue
                            
                            if not duration_clicked:
                                print("⚠️  重新尝试后仍未找到'1分钟以下'选项，继续执行...")
                        except Exception as e:
                            print(f"再次点击筛选按钮时出错: {e}")
                        
                except Exception as e:
                    print(f"查找时长选项时出错: {e}")
                
                break
            except Exception as e:
                print(f"点击第 {i+1} 个筛选元素时出错: {e}")
                continue
        
        if not filter_clicked:
            print("⚠️  未成功点击任何筛选按钮，继续执行...")
    except Exception as e:
        print(f"查找筛选按钮时出错: {e}")

    print("开始收集视频ID...")
    unique_aweme_ids = []
    scroll_attempts = 0
    max_scroll_attempts = 100  # 增加最大滚动次数以收集更多视频
    no_new_data_count = 0
    max_no_new_data = 8  # 增加容忍度

    # 加载全局已下载的视频，避免重复收集
    global_downloaded = load_global_downloaded_videos()
    print(f"全局已下载视频数量: {len(global_downloaded)}")

    while len(unique_aweme_ids) < max_videos and scroll_attempts < max_scroll_attempts:
        scroll_attempts += 1
        print(f"第 {scroll_attempts} 次滚动，当前已收集 {len(unique_aweme_ids)}/{max_videos} 个视频ID")

        # 滚动页面
        page.scroll.to_bottom()
        time.sleep(3)  # 增加等待时间

        # 尝试获取网络请求数据
        try:
            packet = page.listen.wait(timeout=8)  # 增加超时时间
            if packet and packet.response:
                try:
                    body = packet.response.body

                    # 使用改进的JSON解析方法
                    aweme_ids_found = extract_aweme_ids_from_json(body)

                    # 判断API类型
                    request_url = packet.url if hasattr(packet, 'url') else "未知URL"
                    if 'search/stream' in request_url:
                        api_type = "首次搜索API"
                    elif 'search/single' in request_url:
                        api_type = "滚动加载API"
                    else:
                        api_type = "未知API"

                    if aweme_ids_found:
                        # 过滤掉已下载的视频和已收集的视频
                        new_ids = []
                        for aid in aweme_ids_found:
                            if aid not in unique_aweme_ids and aid not in global_downloaded:
                                new_ids.append(aid)

                        if new_ids:
                            # 去重新增的ID
                            unique_new_ids = list(set(new_ids))
                            unique_aweme_ids.extend(unique_new_ids)
                            print(f"通过{api_type}新发现 {len(unique_new_ids)} 个唯一视频ID (原始{len(aweme_ids_found)}个，过滤后{len(new_ids)}个)")
                            no_new_data_count = 0  # 重置计数器
                        else:
                            no_new_data_count += 1
                            print(f"通过{api_type}获取到数据但无新ID (连续 {no_new_data_count} 次)")
                    else:
                        no_new_data_count += 1
                        print(f"本次滚动未发现视频ID (连续 {no_new_data_count} 次)")

                except Exception as e:
                    print(f"处理网络数据时发生错误: {e}")
                    no_new_data_count += 1
            else:
                no_new_data_count += 1
                print(f"未获取到网络数据 (连续 {no_new_data_count} 次)")

        except Exception as e:
            # 处理 DrissionPage 的监听错误
            print(f"监听网络请求时发生错误: {e}")
            no_new_data_count += 1

        # 如果连续多次没有新数据，可能已经到底了
        if no_new_data_count >= max_no_new_data:
            print(f"连续 {max_no_new_data} 次未获取到新数据，可能已到页面底部")
            break

        # 每10次滚动显示一次进度
        if scroll_attempts % 10 == 0:
            print(f"进度更新: 已滚动 {scroll_attempts} 次，收集到 {len(unique_aweme_ids)} 个视频ID")

    page.quit()
    print(f"视频ID收集完成。总共收集到 {len(unique_aweme_ids)} 个视频ID (目标: {max_videos})")

    if len(unique_aweme_ids) < max_videos:
        print(f"⚠️  警告: 只收集到 {len(unique_aweme_ids)} 个视频ID，少于目标 {max_videos} 个")

    return unique_aweme_ids

def extract_and_download_videos(search_url, current_keyword_for_log: str, max_videos=84):
    """
    改进的视频提取和下载函数，支持断点续传
    """
    # 加载之前的进度
    downloaded_videos, collected_aweme_ids = load_progress(current_keyword_for_log)

    # 如果已收集的ID不够，需要重新收集
    if len(collected_aweme_ids) < max_videos:
        print(f"需要收集更多视频ID (当前: {len(collected_aweme_ids)}, 目标: {max_videos})")
        new_aweme_ids = scroll_and_collect_video_ids(search_url, current_keyword_for_log, max_videos)

        # 合并新旧ID，去重
        for aweme_id in new_aweme_ids:
            if aweme_id not in collected_aweme_ids:
                collected_aweme_ids.append(aweme_id)

        print(f"总共收集到 {len(collected_aweme_ids)} 个视频ID")

        # 保存收集到的ID
        save_progress(current_keyword_for_log, downloaded_videos, collected_aweme_ids)

    # 开始下载视频
    downloaded_count = len(downloaded_videos)
    print(f"开始下载视频，已下载: {downloaded_count}, 目标: {max_videos}")

    for i, aweme_id in enumerate(collected_aweme_ids):
        if downloaded_count >= max_videos:
            print(f"已达到下载数量上限 ({max_videos})")
            break

        # 检查是否已在当前关键词下载过
        if aweme_id in downloaded_videos:
            print(f"视频 {aweme_id} 在当前关键词下已下载过，跳过")
            continue

        # 检查是否在全局已下载过
        global_downloaded = load_global_downloaded_videos()
        if aweme_id in global_downloaded:
            print(f"视频 {aweme_id} 已在其他关键词下载过，跳过")
            # 虽然跳过下载，但仍记录到当前关键词的已下载列表中
            downloaded_videos.append(aweme_id)
            downloaded_count += 1
            save_progress(current_keyword_for_log, downloaded_videos, collected_aweme_ids)
            continue

        print(f"正在下载第 {downloaded_count + 1}/{max_videos} 个视频 (ID: {aweme_id})")

        try:
            result = download_douyin_video(aweme_id, current_keyword_for_log)
            if result:  # 下载成功
                downloaded_videos.append(aweme_id)
                downloaded_count += 1

                # 添加到全局已下载列表
                add_to_global_downloaded(aweme_id)

                # 每下载一个视频就保存一次进度
                save_progress(current_keyword_for_log, downloaded_videos, collected_aweme_ids)
                print(f"进度: {downloaded_count}/{max_videos}")
            else:
                print(f"视频 {aweme_id} 下载失败")

        except Exception as e:
            print(f"下载视频 {aweme_id} 时发生错误: {e}")

        # 下载间隔，避免请求过于频繁
        time.sleep(2)

    print(f"下载任务完成。总共成功下载了 {downloaded_count} 个视频。")

def main():
    """主函数"""
    keywords_file = "keywords.txt"
    default_search_keyword = "好物推荐"  # 改为中文默认关键词
    max_videos_per_keyword = 84  # 每个关键词最多下载多少个视频

    print("=== 抖音视频批量下载工具 ===")
    print(f"目标下载数量: {max_videos_per_keyword} 个视频/关键词")
    print(f"日志文件: {get_log_filename()}")
    print(f"进度文件: {get_progress_filename()}")
    print()

    keywords_to_search = []

    if os.path.exists(keywords_file):
        print(f"发现关键词文件: {keywords_file}，将从中读取关键词进行搜索。")
        try:
            with open(keywords_file, 'r', encoding='utf-8') as f:
                for line in f:
                    keyword = line.strip()
                    if keyword and not keyword.startswith('#'):  # 支持注释行
                        keywords_to_search.append(keyword)
            if not keywords_to_search:
                print(f"{keywords_file} 为空或只有注释，将使用默认关键词。")
        except IOError as e:
            print(f"读取 {keywords_file} 时发生错误: {e}。将使用默认关键词。")
    else:
        print(f"未找到关键词文件: {keywords_file}，将使用默认关键词进行搜索。")

    if not keywords_to_search:
        print(f"使用默认关键词 '{default_search_keyword}' 进行搜索。")
        keywords_to_search.append(default_search_keyword)

    print(f"\n将要处理以下关键词列表 (共 {len(keywords_to_search)} 个):")
    for i, kw in enumerate(keywords_to_search):
        print(f"{i+1}. {kw}")
    print("-"*50)

    # 检查是否有未完成的进度
    progress_file = get_progress_filename()
    if os.path.exists(progress_file):
        print(f"\n发现进度文件: {progress_file}")
        try:
            with open(progress_file, 'rb') as f:
                progress_data = pickle.load(f)
            current_keyword = progress_data.get('keyword')
            downloaded_count = len(progress_data.get('downloaded_videos', []))
            collected_count = len(progress_data.get('collected_aweme_ids', []))

            print(f"上次处理的关键词: {current_keyword}")
            print(f"已下载: {downloaded_count} 个视频")
            print(f"已收集: {collected_count} 个视频ID")

            if current_keyword in keywords_to_search and downloaded_count < max_videos_per_keyword:
                response = input(f"\n是否继续上次的下载任务？(y/n): ").strip().lower()
                if response == 'y':
                    # 将当前关键词移到列表开头
                    keywords_to_search.remove(current_keyword)
                    keywords_to_search.insert(0, current_keyword)
                    print(f"将继续下载关键词 '{current_keyword}' 的视频")
                else:
                    print("将重新开始下载")
        except Exception as e:
            print(f"读取进度文件时发生错误: {e}")

    print(f"\n开始处理关键词...")

    for i, keyword in enumerate(keywords_to_search):
        print(f"\n{'='*20} 第 {i+1}/{len(keywords_to_search)} 个关键词 {'='*20}")
        print(f"关键词: '{keyword}'")
        print(f"目标下载数量: {max_videos_per_keyword}")

        try:
            search_url_formatted = f"https://www.douyin.com/search/{keyword}?type=video"
            extract_and_download_videos(search_url_formatted, current_keyword_for_log=keyword, max_videos=max_videos_per_keyword)
            print(f"✓ 完成关键词 '{keyword}' 的处理")
        except KeyboardInterrupt:
            print(f"\n用户中断了程序，当前进度已保存")
            print(f"下次运行时可以继续下载关键词 '{keyword}'")
            break
        except Exception as e:
            print(f"✗ 处理关键词 '{keyword}' 时发生错误: {e}")
            print("继续处理下一个关键词...")
            continue

    print(f"\n{'='*50}")
    print("所有关键词处理完毕！")
    print(f"查看下载记录: {get_log_filename()}")
    print("运行 'python check_progress.py' 查看详细进度")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n程序被用户中断")
    except Exception as e:
        print(f"\n程序发生未预期的错误: {e}")
        print("请检查网络连接和依赖库是否正确安装")