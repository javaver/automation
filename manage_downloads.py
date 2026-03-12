#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
管理下载记录的工具
"""

import os
import csv
from douyin_search import (
    load_global_downloaded_videos, 
    save_global_downloaded_videos,
    get_global_downloaded_filename,
    get_log_filename
)

def show_download_stats():
    """显示下载统计信息"""
    print("=== 抖音视频下载统计 ===")
    
    # 全局下载统计
    global_downloaded = load_global_downloaded_videos()
    print(f"全局已下载视频数量: {len(global_downloaded)}")
    
    # CSV日志统计
    log_file = get_log_filename()
    if os.path.exists(log_file):
        try:
            with open(log_file, 'r', encoding='utf-8-sig') as f:
                lines = f.readlines()
            csv_count = len(lines) - 1  # 减去表头
            print(f"CSV日志记录数量: {csv_count}")
            
            # 按关键词统计
            keyword_stats = {}
            if len(lines) > 1:
                for line in lines[1:]:  # 跳过表头
                    if line.strip():
                        parts = line.strip().split(',')
                        if len(parts) >= 2:
                            keyword = parts[1]
                            keyword_stats[keyword] = keyword_stats.get(keyword, 0) + 1
                
                print(f"\n各关键词下载统计:")
                for keyword, count in keyword_stats.items():
                    print(f"  {keyword}: {count} 个视频")
                    
        except Exception as e:
            print(f"读取CSV日志时出错: {e}")
    else:
        print(f"CSV日志文件不存在: {log_file}")
    
    print(f"\n目标: 12个关键词 × 84个视频 = 1008个视频")
    if global_downloaded:
        progress = len(global_downloaded) / 1008 * 100
        print(f"当前进度: {progress:.1f}%")

def sync_global_from_csv():
    """从CSV日志同步全局下载记录"""
    print("=== 从CSV日志同步全局下载记录 ===")
    
    log_file = get_log_filename()
    if not os.path.exists(log_file):
        print(f"CSV日志文件不存在: {log_file}")
        return
    
    try:
        # 从CSV中提取所有视频链接的ID
        video_ids_from_csv = []
        with open(log_file, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                video_url = row.get('视频链接', '')
                if 'vid=' in video_url:
                    # 从URL中提取视频ID
                    vid_start = video_url.find('vid=') + 4
                    vid_end = video_url.find('&', vid_start)
                    if vid_end == -1:
                        vid_end = len(video_url)
                    video_id = video_url[vid_start:vid_end]
                    if video_id and video_id not in video_ids_from_csv:
                        video_ids_from_csv.append(video_id)
        
        print(f"从CSV中提取到 {len(video_ids_from_csv)} 个视频ID")
        
        # 更新全局下载记录
        current_global = load_global_downloaded_videos()
        print(f"当前全局记录: {len(current_global)} 个视频ID")
        
        # 合并记录
        updated_global = list(set(current_global + video_ids_from_csv))
        print(f"合并后: {len(updated_global)} 个唯一视频ID")
        
        # 保存更新后的全局记录
        save_global_downloaded_videos(updated_global)
        print("✓ 全局下载记录已更新")
        
    except Exception as e:
        print(f"同步时发生错误: {e}")

def clean_global_downloads():
    """清理全局下载记录"""
    print("=== 清理全局下载记录 ===")
    
    global_file = get_global_downloaded_filename()
    if os.path.exists(global_file):
        try:
            os.remove(global_file)
            print(f"✓ 已删除全局下载记录文件: {global_file}")
        except Exception as e:
            print(f"删除文件时出错: {e}")
    else:
        print(f"全局下载记录文件不存在: {global_file}")

def show_keyword_progress():
    """显示各关键词的进度"""
    print("=== 各关键词下载进度 ===")
    
    # 读取关键词列表
    keywords_file = "keywords.txt"
    keywords = []
    if os.path.exists(keywords_file):
        with open(keywords_file, 'r', encoding='utf-8') as f:
            for line in f:
                keyword = line.strip()
                if keyword and not keyword.startswith('#'):
                    keywords.append(keyword)
    
    if not keywords:
        print("未找到关键词列表")
        return
    
    # 统计每个关键词的下载数量
    log_file = get_log_filename()
    keyword_counts = {kw: 0 for kw in keywords}
    
    if os.path.exists(log_file):
        try:
            with open(log_file, 'r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    keyword = row.get('热榜话题', '')
                    if keyword in keyword_counts:
                        keyword_counts[keyword] += 1
        except Exception as e:
            print(f"读取CSV时出错: {e}")
    
    # 显示进度
    total_target = len(keywords) * 84
    total_downloaded = sum(keyword_counts.values())
    
    print(f"总体进度: {total_downloaded}/{total_target} ({total_downloaded/total_target*100:.1f}%)")
    print(f"\n各关键词详细进度:")
    
    for keyword in keywords:
        count = keyword_counts[keyword]
        progress = count / 84 * 100
        status = "✓" if count >= 84 else "○"
        print(f"  {status} {keyword}: {count}/84 ({progress:.1f}%)")

def main():
    """主菜单"""
    while True:
        print("\n" + "="*50)
        print("抖音视频下载管理工具")
        print("="*50)
        print("1. 显示下载统计")
        print("2. 显示关键词进度")
        print("3. 从CSV同步全局记录")
        print("4. 清理全局下载记录")
        print("0. 退出")
        print("-"*50)
        
        choice = input("请选择操作 (0-4): ").strip()
        
        if choice == '1':
            show_download_stats()
        elif choice == '2':
            show_keyword_progress()
        elif choice == '3':
            sync_global_from_csv()
        elif choice == '4':
            confirm = input("确认清理全局下载记录？(y/n): ").strip().lower()
            if confirm == 'y':
                clean_global_downloads()
        elif choice == '0':
            print("退出程序")
            break
        else:
            print("无效选择，请重新输入")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n程序被用户中断")
    except Exception as e:
        print(f"\n程序出错: {e}")
        import traceback
        traceback.print_exc()
