#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
查看当前下载进度的工具
"""

import os
import pickle
from datetime import datetime
from douyin_search import get_progress_filename, get_log_filename

def check_current_progress():
    """检查当前的下载进度"""
    print("=== 抖音视频下载进度检查 ===")
    
    # 检查进度文件
    progress_file = get_progress_filename()
    if os.path.exists(progress_file):
        try:
            with open(progress_file, 'rb') as f:
                progress_data = pickle.load(f)
            
            print(f"进度文件: {progress_file}")
            print(f"关键词: {progress_data.get('keyword', '未知')}")
            print(f"最后更新时间: {progress_data.get('last_update', '未知')}")
            
            downloaded_videos = progress_data.get('downloaded_videos', [])
            collected_aweme_ids = progress_data.get('collected_aweme_ids', [])
            
            print(f"已下载视频数量: {len(downloaded_videos)}")
            print(f"已收集视频ID数量: {len(collected_aweme_ids)}")
            
            if downloaded_videos:
                print(f"已下载的视频ID: {downloaded_videos[:10]}{'...' if len(downloaded_videos) > 10 else ''}")
            
            remaining = len(collected_aweme_ids) - len(downloaded_videos)
            if remaining > 0:
                print(f"剩余待下载: {remaining} 个视频")
            else:
                print("所有收集到的视频都已下载完成")
                
        except Exception as e:
            print(f"读取进度文件时发生错误: {e}")
    else:
        print(f"未找到进度文件: {progress_file}")
    
    print()
    
    # 检查日志文件
    log_file = get_log_filename()
    if os.path.exists(log_file):
        try:
            with open(log_file, 'r', encoding='utf-8-sig') as f:
                lines = f.readlines()
            
            print(f"日志文件: {log_file}")
            print(f"总记录数: {len(lines) - 1} 条 (不包括表头)")  # 减去表头
            
            if len(lines) > 1:
                print("最近的几条下载记录:")
                # 显示最后几条记录
                for line in lines[-6:-1]:  # 显示最后5条记录，排除最后一行可能的空行
                    if line.strip():
                        parts = line.strip().split(',')
                        if len(parts) >= 4:
                            print(f"  时间: {parts[0]}, 关键词: {parts[1]}, 标题: {parts[2][:30]}...")
                        
        except Exception as e:
            print(f"读取日志文件时发生错误: {e}")
    else:
        print(f"未找到日志文件: {log_file}")
    
    print("\n=== 检查完成 ===")

def clean_progress():
    """清理进度文件（重新开始）"""
    progress_file = get_progress_filename()
    if os.path.exists(progress_file):
        try:
            os.remove(progress_file)
            print(f"已删除进度文件: {progress_file}")
            print("下次运行将重新开始下载")
        except Exception as e:
            print(f"删除进度文件时发生错误: {e}")
    else:
        print(f"进度文件不存在: {progress_file}")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "clean":
        clean_progress()
    else:
        check_current_progress()
        print("\n提示: 运行 'python check_progress.py clean' 可以清理进度文件重新开始")
