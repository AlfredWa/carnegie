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
    co.no_imgs(True)   # 极致提速：不加载图片
    co.mute(True)      # 静音
    co.set_argument('--ignore-certificate-errors')
    return ChromiumPage(co)

def scrape_carnegie_to_json():
    # 🌟 1. 在启动任何东西之前，先让用户输入文件夹名
    folder_name = input("请输入要保存的文件夹名称 (按回车默认使用 'carnegie_articles'): ").strip()
    if not folder_name:
        folder_name = "carnegie_articles"

    # 🌟 2. 动态计算绝对路径：当前脚本的上一级目录
    # __file__ 是当前脚本的路径
    current_script_dir = os.path.dirname(os.path.abspath(__file__)) 
    # dirname(当前目录) 就会得到上一级目录
    parent_dir = os.path.dirname(current_script_dir) 
    # 将上一级目录与用户输入的文件夹名拼接
    output_dir = os.path.join(parent_dir, folder_name)

    # 🌟 3. 检查并创建文件夹 (exist_ok=True 意味着如果存在也不会报错)
    os.makedirs(output_dir, exist_ok=True)
    print(f"\n📁 数据将保存在上一级目录: {output_dir}\n")

    print("🚀 正在启动高性能 DrissionPage 浏览器 (可视化/无图提速模式)...")
    page = get_optimized_browser()
    
    # --- 第一步：在首页收集所有目标文章的链接 ---
    index_url = "https://carnegieendowment.org/research"
    print(f"正在访问首页 {index_url}...")
    
    for attempt in range(3):
        try:
            page.get(index_url, retry=2, interval=1)
            page.ele('xpath://article | //h2', timeout=15)
            time.sleep(1)
            break
        except Exception as e:
            print(f"首页加载超时，正在重试 ({attempt+1}/3)...")
    
    cookie_btn = page.ele('@id=onetrust-accept-btn-handler', timeout=2)
    if cookie_btn:
        cookie_btn.click()

    articles_list = []
    seen_links = set() 
    
    elements = page.eles('xpath://article | //h2')
    print(f"网页加载完毕，开始提取链接...")
    
    for ele in elements:
        if ele.tag == 'h2' and ele.text and 'All Research' in ele.text:
            print("\n🚨 遇到 'All Research' 标题，停止收集后续文章！")
            break
            
        if ele.tag == 'article':
            try:
                # 1. 提取标题
                title_span = ele.ele('xpath:.//span[contains(@class, "text-headline")]', timeout=0.5)
                title = title_span.text.strip() if title_span else "无标题"
                
                # 2. 提取链接
                link_node = ele.ele('tag:a', timeout=0.5)
                link = link_node.attr('href') if link_node else ""
                if link and link.startswith('/'):
                    link = "https://carnegieendowment.org" + link
                
                # 首页仍然抓取作者，但仅作为详情页抓取失败时的“备用兜底”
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
                    print(f"已捕获目标链接: {title[:35]}...")
            except Exception:
                pass

    print(f"\n✅ 首页提取完毕，共找到 {len(articles_list)} 篇待爬文章。\n")

    if not articles_list:
        print("未找到任何文章，程序退出。")
        page.quit()
        return

    # --- 第二步：挨个进入详情页抓取 body, date 和 完整 author ---
    for i, article_info in enumerate(articles_list):
        print(f"[{i+1}/{len(articles_list)}] 正在抓取详情页: {article_info['title'][:30]}...")
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                page.get(article_info['link'])
                time.sleep(1)
                
                # 1. 抓取日期
                date_str = ""
                date_span = page.ele('xpath://span[contains(text(), "Published on")]/following-sibling::span', timeout=1)
                
                if date_span:
                    date_str = date_span.text.strip()
                else:
                    time_ele = page.ele('tag:time', timeout=0.5)
                    if time_ele:
                        date_str = time_ele.text.strip()
                
                # 2. 抓取正文
                body_str = ""
                body_elements = page.eles('.payload-richtext', timeout=0.5)
                
                if body_elements:
                     texts = [ele.text.strip() for ele in body_elements if ele.text]
                     body_str = "\n\n".join(texts)
                else:
                     main_content = page.ele('tag:main', timeout=0.5) or \
                                    page.ele('.article-body', timeout=0.5) or \
                                    page.ele('tag:article', timeout=0.5)
                     if main_content:
                         p_tags = main_content.eles('xpath:.//p | .//h2 | .//h3 | .//h4 | .//li')
                         texts = [p.text.strip() for p in p_tags if p.text]
                         body_str = "\n\n".join(texts)
                     else:
                         p_tags = page.eles('tag:p')
                         texts = [p.text.strip() for p in p_tags if p.text]
                         body_str = "\n".join(texts)

                # 3. 抓取完整作者
                detail_author = ""
                by_span = page.ele('xpath://span[starts-with(normalize-space(text()), "By")]', timeout=0.5)
                if by_span:
                    raw_text = by_span.parent().text
                    detail_author = re.sub(r'(?i)^By\s*', '', raw_text).strip()
                
                if not detail_author:
                    author_ele = page.ele('xpath://*[contains(@class, "whitespace-nowrap")]', timeout=0.5)
                    if author_ele:
                        detail_author = author_ele.text.strip()
                        detail_author = re.sub(r'(?i)^By\s*', '', detail_author).strip()
                        
                if detail_author:
                    detail_author = detail_author.replace('…', '').replace('...', '').strip()
                    detail_author = detail_author.rstrip(',')
                
                final_author = detail_author if detail_author else article_info['fallback_author']

                # 4. 组装 JSON
                final_data = {
                    "title": article_info['title'],
                    "author": final_author,
                    "institution": "Carnegie Endowment for International Peace",
                    "date": date_str, 
                    "body": body_str,
                    "link": article_info['link']
                }
                
                # 5. 保存到目标路径
                safe_filename = sanitize_filename(article_info['title'])
                if not safe_filename:
                    safe_filename = f"article_{i+1}"
                    
                file_path = os.path.join(output_dir, f"{safe_filename}.json")
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(final_data, f, ensure_ascii=False, indent=4)
                
                break 
                
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"  ⚠️ 网络波动，2秒后进行第 {attempt + 2} 次重试...")
                    time.sleep(2)
                else:
                    print(f"  ❌ 彻底抓取失败: {e}")

    page.quit()
    print(f"\n🎉 运行结束！所有 JSON 文件已安全降落至: {output_dir}")

if __name__ == '__main__':
    scrape_carnegie_to_json()