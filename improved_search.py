#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
改进的抖音搜索功能 - 基于调试发现的API端点
"""

from DrissionPage import ChromiumPage
import re
import json
import time
from datetime import datetime
import urllib.parse

def improved_search_and_collect(search_url, keyword, max_videos=20, keep_browser_open=True):
    """
    改进的搜索和收集函数，基于发现的API模式
    """
    print("=== 改进的抖音搜索功能 ===")
    print(f"搜索关键词: {keyword}")
    print(f"目标收集数量: {max_videos}")
    print(f"保持浏览器打开: {keep_browser_open}")
    print("-" * 60)
    
    # 创建浏览器实例
    page = ChromiumPage()

    # 监听两个不同的搜索API
    initial_api = 'aweme/v1/web/general/search/stream'  # 首次搜索
    scroll_api = 'aweme/v1/web/general/search/single'   # 滚动加载

    print(f"开始监听两个API端点:")
    print(f"  1. 首次搜索API: {initial_api}")
    print(f"  2. 滚动加载API: {scroll_api}")

    page.listen.start(initial_api)
    page.listen.start(scroll_api)
    
    # 打开搜索页面
    print(f"\n正在打开搜索页面...")
    page.get(search_url)
    
    # 等待页面加载
    print("等待页面加载...")
    time.sleep(3)
    
    print(f"页面标题: {page.title}")
    print(f"当前URL: {page.url}")
    
    unique_aweme_ids = []
    collected_requests = []
    
    # 第一阶段：捕获初始请求
    print(f"\n=== 第一阶段：捕获初始API请求 ===")
    
    # 等待初始API请求
    for attempt in range(10):
        try:
            print(f"等待初始API请求 (尝试 {attempt + 1}/10)...")
            packet = page.listen.wait(timeout=3)
            
            if packet and packet.response:
                request_url = packet.url if hasattr(packet, 'url') else "未知URL"

                # 判断API类型
                if 'search/stream' in request_url:
                    api_type = "首次搜索API"
                elif 'search/single' in request_url:
                    api_type = "滚动加载API"
                else:
                    api_type = "未知API"

                print(f"✓ 捕获到{api_type}: {request_url[:100]}...")

                # 解析响应
                try:
                    body = packet.response.body
                    if isinstance(body, bytes):
                        body_text = body.decode('utf-8', errors='ignore')
                    else:
                        body_text = str(body)
                    
                    # 查找视频ID
                    aweme_ids = re.findall(r'"aweme_id":\s*"(\d+)"', body_text)
                    
                    if aweme_ids:
                        print(f"✓ 发现 {len(aweme_ids)} 个视频ID")
                        
                        # 添加新的ID
                        new_count = 0
                        for aweme_id in aweme_ids:
                            if aweme_id not in unique_aweme_ids:
                                unique_aweme_ids.append(aweme_id)
                                new_count += 1
                        
                        print(f"✓ 新增 {new_count} 个唯一ID，总计: {len(unique_aweme_ids)}")
                        
                        # 记录请求信息
                        collected_requests.append({
                            'url': request_url,
                            'aweme_ids': aweme_ids,
                            'response_size': len(body_text),
                            'stage': 'initial',
                            'api_type': api_type
                        })
                        
                        # 如果已经收集到足够的视频，可以结束
                        if len(unique_aweme_ids) >= max_videos:
                            print(f"✓ 已收集到足够的视频ID ({len(unique_aweme_ids)}/{max_videos})")
                            break
                    else:
                        print("- 响应中未找到视频ID")
                        
                except Exception as e:
                    print(f"✗ 处理API响应时出错: {e}")
                    
            else:
                print("- 未捕获到有效的API响应")
                
        except Exception as e:
            print(f"- 等待API请求超时或出错: {e}")
            break
    
    # 第二阶段：通过滚动触发更多请求
    if len(unique_aweme_ids) < max_videos:
        print(f"\n=== 第二阶段：滚动页面获取更多数据 ===")
        print(f"当前已收集: {len(unique_aweme_ids)}, 目标: {max_videos}")
        
        scroll_attempts = 0
        max_scroll_attempts = 10
        no_new_data_count = 0
        max_no_new_data = 3
        
        while len(unique_aweme_ids) < max_videos and scroll_attempts < max_scroll_attempts:
            scroll_attempts += 1
            current_time = datetime.now().strftime("%H:%M:%S")
            
            print(f"\n[{current_time}] 第 {scroll_attempts} 次滚动")
            print(f"当前已收集: {len(unique_aweme_ids)} 个视频ID")
            
            # 滚动页面
            print("执行滚动操作...")
            page.scroll.to_bottom()
            
            # 等待可能的API请求
            print("等待新的API请求...")
            time.sleep(5)  # 增加等待时间
            
            # 尝试捕获新的API请求
            found_new_data = False
            for capture_attempt in range(5):
                try:
                    packet = page.listen.wait(timeout=2)
                    
                    if packet and packet.response:
                        request_url = packet.url if hasattr(packet, 'url') else "未知URL"

                        # 判断滚动时的API类型
                        if 'search/stream' in request_url:
                            scroll_api_type = "首次搜索API"
                        elif 'search/single' in request_url:
                            scroll_api_type = "滚动加载API"
                        else:
                            scroll_api_type = "未知API"

                        print(f"  ✓ 捕获到滚动触发的{scroll_api_type}")

                        try:
                            body = packet.response.body
                            if isinstance(body, bytes):
                                body_text = body.decode('utf-8', errors='ignore')
                            else:
                                body_text = str(body)
                            
                            aweme_ids = re.findall(r'"aweme_id":\s*"(\d+)"', body_text)
                            
                            if aweme_ids:
                                print(f"  ✓ 发现 {len(aweme_ids)} 个视频ID")
                                
                                new_count = 0
                                for aweme_id in aweme_ids:
                                    if aweme_id not in unique_aweme_ids:
                                        unique_aweme_ids.append(aweme_id)
                                        new_count += 1
                                
                                if new_count > 0:
                                    print(f"  ✓ 新增 {new_count} 个唯一ID")
                                    found_new_data = True
                                    no_new_data_count = 0
                                    
                                    collected_requests.append({
                                        'url': request_url,
                                        'aweme_ids': aweme_ids,
                                        'response_size': len(body_text),
                                        'stage': f'scroll_{scroll_attempts}',
                                        'api_type': scroll_api_type
                                    })
                                else:
                                    print(f"  - 所有ID都已存在")
                            else:
                                print(f"  - 响应中未找到视频ID")
                                
                        except Exception as e:
                            print(f"  ✗ 处理滚动API响应时出错: {e}")
                            
                    else:
                        break  # 没有更多请求
                        
                except Exception as e:
                    break  # 超时或其他错误
            
            if not found_new_data:
                no_new_data_count += 1
                print(f"本次滚动未发现新数据 (连续 {no_new_data_count} 次)")
                
                if no_new_data_count >= max_no_new_data:
                    print(f"连续 {max_no_new_data} 次未获取到新数据，停止滚动")
                    break
            
            print(f"当前总计: {len(unique_aweme_ids)} 个唯一视频ID")
    
    # 输出最终统计
    print(f"\n" + "=" * 60)
    print("最终收集结果:")
    print(f"成功收集的视频ID数量: {len(unique_aweme_ids)}")
    print(f"成功的API请求数量: {len(collected_requests)}")
    
    if unique_aweme_ids:
        print(f"\n收集到的视频ID列表:")
        for i, aweme_id in enumerate(unique_aweme_ids, 1):
            print(f"  {i:2d}. {aweme_id}")
    
    if collected_requests:
        print(f"\nAPI请求详情:")
        for i, req in enumerate(collected_requests, 1):
            print(f"  请求 {i} ({req['stage']}) - {req['api_type']}:")
            print(f"    URL: {req['url'][:80]}...")
            print(f"    响应大小: {req['response_size']} 字符")
            print(f"    视频ID数量: {len(req['aweme_ids'])}")
    
    # 根据参数决定是否关闭浏览器
    if keep_browser_open:
        print(f"\n浏览器保持打开状态，可以手动检查页面")
        print("按 Enter 键关闭浏览器...")
        input()
    
    page.quit()
    return unique_aweme_ids

if __name__ == "__main__":
    # 测试参数
    test_keyword = "好物推荐"
    search_url = f"https://www.douyin.com/search/{test_keyword}?type=general"
    
    print("开始改进的抖音搜索测试")
    
    try:
        result = improved_search_and_collect(
            search_url=search_url,
            keyword=test_keyword,
            max_videos=30,  # 尝试收集30个视频
            keep_browser_open=True
        )
        
        print(f"\n=== 测试完成 ===")
        print(f"最终收集到 {len(result)} 个视频ID")
        
        if result:
            print("可以用这些ID进行视频下载测试")
        
    except KeyboardInterrupt:
        print(f"\n测试被用户中断")
    except Exception as e:
        print(f"\n测试过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
