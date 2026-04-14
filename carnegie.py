import os
import json
import re
import time
from DrissionPage import ChromiumPage, ChromiumOptions

def sanitize_filename(name):
    """清理文件名中的非法字符"""
    safe_name = re.sub(r'[\\/*?:"<>|]', "", name)
    return safe_name[:120].strip()

def get_optimized_browser():
    """配置浏览器底层的优化参数"""
    co = ChromiumOptions()
    co.headless(False) # 保持界面显示
    co.no_imgs(True)   # 不加载图片提高速度
    co.mute(True)      
    co.set_argument('--ignore-certificate-errors')
    return ChromiumPage(co)

def scrape_carnegie_to_json():
    # 🌟 1. 直接指定目标文件夹名称为 "input"
    folder_name = "input"

    # 🌟 2. 核心路径逻辑：向上追溯到 xxx 目录
    # 路径示意: xxx/scraper/python_script_folder/carnegie.py
    script_path = os.path.abspath(__file__)
    script_dir = os.path.dirname(script_path)       # 到达: python_script_folder
    scraper_dir = os.path.dirname(script_dir)      # 到达: scraper
    root_xxx = os.path.dirname(scraper_dir)        # 到达: xxx
    
    # 拼接最终输出路径: xxx/input
    output_dir = os.path.join(root_xxx, folder_name)

    # 🌟 3. 检查并创建文件夹
    os.makedirs(output_dir, exist_ok=True)
    print(f"\n📁 爬虫启动！所有文件将直接存入: {output_dir}\n")

    page = get_optimized_browser()
    
    index_url = "https://carnegieendowment.org/research"
    print(f"正在访问首页 {index_url}...")
    
    for attempt in range(3):
        try:
            page.get(index_url, retry=2, interval=1)
            page.ele('xpath://article | //h2', timeout=15)
            time.sleep(1)
            break
        except Exception:
            print(f"首页加载超时，正在重试 ({attempt+1}/3)...")
    
    cookie_btn = page.ele('@id=onetrust-accept-btn-handler', timeout=2)
    if cookie_btn:
        cookie_btn.click()

    articles_list = []
    seen_links = set() 
    
    elements = page.eles('xpath://article | //h2')
    
    for ele in elements:
        if ele.tag == 'h2' and ele.text and 'All Research' in ele.text:
            print("\n🚨 遇到 'All Research'，停止收集！")
            break
            
        if ele.tag == 'article':
            try:
                title_span = ele.ele('xpath:.//span[contains(@class, "text-headline")]', timeout=0.5)
                title = title_span.text.strip() if title_span else "无标题"
                
                link_node = ele.ele('tag:a', timeout=0.5)
                link = link_node.attr('href') if link_node else ""
                if link and link.startswith('/'):
                    link = "https://carnegieendowment.org" + link
                
                # 首页抓取临时作者信息兜底
                fallback_author = ""
                author_ele = ele.ele('xpath:.//*[contains(@class, "whitespace-nowrap")]', timeout=0.5)
                if author_ele:
                    fallback_author = author_ele.text.strip()
                
                if link and link not in seen_links:
                    seen_links.add(link)
                    articles_list.append({
                        "title": title,
                        "fallback_author": fallback_author,
                        "link": link
                    })
                    print(f"已捕获链接: {title[:30]}...")
            except Exception:
                pass

    print(f"\n✅ 链接收集完毕，共 {len(articles_list)} 篇。开始进入详情页抓取...\n")

    for i, article_info in enumerate(articles_list):
        print(f"[{i+1}/{len(articles_list)}] 正在处理: {article_info['title'][:25]}...")
        
        for attempt in range(3):
            try:
                page.get(article_info['link'])
                time.sleep(1)
                
                # 抓取日期
                date_str = ""
                date_span = page.ele('xpath://span[contains(text(), "Published on")]/following-sibling::span', timeout=1)
                if date_span:
                    date_str = date_span.text.strip()
                
                # 抓取正文 (多章节/单章节通用策略)
                body_elements = page.eles('.payload-richtext')
                if body_elements:
                     body_str = "\n\n".join([e.text.strip() for e in body_elements if e.text])
                else:
                     p_tags = page.eles('tag:p')
                     body_str = "\n".join([p.text for p in p_tags if p.text])

                # 抓取完整作者 (解决详情页省略号问题)
                detail_author = ""
                by_span = page.ele('xpath://span[starts-with(normalize-space(text()), "By")]', timeout=1)
                if by_span:
                    detail_author = re.sub(r'(?i)^By\s*', '', by_span.parent().text).strip()
                
                if detail_author:
                    detail_author = detail_author.replace('…', '').strip().rstrip(',')
                
                final_author = detail_author if detail_author else article_info['fallback_author']

                # 保存 JSON
                final_data = {
                    "title": article_info['title'],
                    "author": final_author,
                    "institution": "Carnegie Endowment for International Peace",
                    "date": date_str, 
                    "body": body_str,
                    "link": article_info['link']
                }
                
                safe_filename = sanitize_filename(article_info['title'])
                file_path = os.path.join(output_dir, f"{safe_filename}.json")
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(final_data, f, ensure_ascii=False, indent=4)
                
                break 
                
            except Exception:
                time.sleep(2)

    page.quit()
    print(f"\n🎉 完美运行！所有 JSON 文件已存入：{output_dir}")

if __name__ == '__main__':
    scrape_carnegie_to_json()