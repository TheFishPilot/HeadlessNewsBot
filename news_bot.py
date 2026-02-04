import asyncio
import os
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path
import re
from playwright.async_api import async_playwright, Page, Browser, BrowserContext
from openai import OpenAI


class NewsSource:
    def __init__(self, name: str, url: str, headline_selectors: List[str], 
                 content_selector: str, title_selector: str = None):
        self.name = name
        self.url = url
        self.headline_selectors = headline_selectors
        self.content_selector = content_selector
        self.title_selector = title_selector


class NewsArticle:
    def __init__(self, title: str, url: str, content: str, source: str):
        self.title = title
        self.url = url
        self.content = content
        self.source = source
        self.summary = ""
        self.extracted_at = datetime.now()


class ContentExtractor:
    def __init__(self):
        self.ad_selectors = [
            'aside', 'footer', 'header', 'nav',
            '.advertisement', '.ads', '.sidebar',
            '.social-media', '.newsletter', '.popup',
            '.cookie-banner', '.modal', '[role="complementary"]',
            '.related-articles', '.recommended', '.sponsored'
        ]
        
        self.content_patterns = [
            r'<article[^>]*>.*?</article>',
            r'<main[^>]*>.*?</main>',
            r'<div[^>]*class="[^"]*content[^"]*"[^>]*>.*?</div>',
            r'<div[^>]*class="[^"]*article[^"]*"[^>]*>.*?</div>'
        ]
    
    async def extract_headlines(self, page: Page, source: NewsSource) -> List[Dict[str, str]]:
        await page.goto(source.url, wait_until='domcontentloaded', timeout=30000)
        
        await self._handle_popups(page)
        await page.wait_for_timeout(2000)
        
        headlines = []
        
        for selector in source.headline_selectors:
            try:
                elements = await page.query_selector_all(selector)
                
                for element in elements:
                    try:
                        link_element = await element.query_selector('a')
                        if not link_element:
                            link_element = element
                        
                        text = await link_element.inner_text()
                        href = await link_element.get_attribute('href')
                        
                        if text and href:
                            text = self._clean_text(text)
                            
                            if len(text) > 10 and not self._is_advertisement(text):
                                if href.startswith('/'):
                                    base_url = '/'.join(source.url.split('/')[:3])
                                    href = base_url + href
                                elif not href.startswith('http'):
                                    href = source.url + '/' + href
                                
                                headlines.append({
                                    'title': text,
                                    'url': href,
                                    'source': source.name
                                })
                        
                    except Exception:
                        continue
                
                if headlines:
                    break
                    
            except Exception:
                continue
        
        return list({h['url']: h for h in headlines}.values())[:10]
    
    async def extract_article_content(self, page: Page, headline: Dict[str, str]) -> Optional[NewsArticle]:
        try:
            await page.goto(headline['url'], wait_until='domcontentloaded', timeout=30000)
            await self._handle_popups(page)
            await page.wait_for_timeout(2000)
            
            title = await self._extract_title(page, headline['title'])
            content = await self._extract_main_content(page)
            
            if content and len(content) > 100:
                return NewsArticle(title, headline['url'], content, headline['source'])
            
        except Exception:
            pass
        
        return None
    
    async def _handle_popups(self, page: Page):
        popup_selectors = [
            '.cookie-banner', '.cookie-consent', '.cookie-popup',
            '.modal', '.popup', '.overlay', '.newsletter-popup',
            '[role="dialog"]', '[aria-modal="true"]',
            '.gdpr-banner', '.privacy-banner'
        ]
        
        for selector in popup_selectors:
            try:
                element = await page.query_selector(selector)
                if element:
                    close_btn = await element.query_selector('button, .close, .dismiss, [aria-label="Close"]')
                    if close_btn:
                        await close_btn.click()
                        await page.wait_for_timeout(500)
            except Exception:
                continue
        
        try:
            await page.keyboard.press('Escape')
        except Exception:
            pass
    
    async def _extract_title(self, page: Page, fallback_title: str) -> str:
        title_selectors = [
            'h1', 'title', '[data-testid="headline"]', 
            '.headline', '.article-title', '.story-title'
        ]
        
        for selector in title_selectors:
            try:
                element = await page.query_selector(selector)
                if element:
                    text = await element.inner_text()
                    if text and len(text) > 10:
                        return self._clean_text(text)
            except Exception:
                continue
        
        return fallback_title
    
    async def _extract_main_content(self, page: Page) -> str:
        content_selectors = [
            'article', 'main', '.article-content', '.story-body',
            '.content', '[data-testid="article-content"]'
        ]
        
        for selector in content_selectors:
            try:
                element = await page.query_selector(selector)
                if element:
                    html = await element.inner_html()
                    text = self._html_to_text(html)
                    
                    if len(text) > 200:
                        return text
            except Exception:
                continue
        
        html = await page.content()
        return self._html_to_text(html)
    
    def _html_to_text(self, html: str) -> str:
        text = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL)
        text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text)
        return self._clean_text(text)
    
    def _clean_text(self, text: str) -> str:
        text = text.strip()
        text = re.sub(r'\n+', ' ', text)
        text = re.sub(r'\s+', ' ', text)
        return text
    
    def _is_advertisement(self, text: str) -> bool:
        ad_keywords = [
            'ad', 'advertisement', 'sponsored', 'promotion',
            'subscribe', 'newsletter', 'cookie', 'privacy'
        ]
        text_lower = text.lower()
        return any(keyword in text_lower for keyword in ad_keywords)


class AISummarizer:
    def __init__(self, api_key: str, model: str = "gpt-3.5-turbo"):
        self.client = OpenAI(api_key=api_key)
        self.model = model
    
    def summarize_article(self, article: NewsArticle, max_length: int = 150) -> str:
        try:
            truncated_content = article.content[:2000]
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": f"You are an expert news summarizer. Create a concise, professional summary of the following news article in exactly 3 sentences. Focus on the key facts and implications. Each sentence should be under {max_length//3} words."
                    },
                    {
                        "role": "user",
                        "content": f"Title: {article.title}\n\nContent: {truncated_content}\n\nSummary:"
                    }
                ],
                max_tokens=200,
                temperature=0.3
            )
            
            summary = response.choices[0].message.content.strip()
            return summary
            
        except Exception as e:
            return f"Summary unavailable due to error: {str(e)}"
    
    def create_executive_brief(self, articles: List[NewsArticle]) -> str:
        if not articles:
            return "No articles available for briefing."
        
        try:
            articles_text = "\n\n".join([
                f"From {article.source}:\nTitle: {article.title}\nSummary: {article.summary}"
                for article in articles
            ])
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are creating an executive daily news briefing. Analyze the provided article summaries and create a cohesive brief that identifies key themes, trends, and important business insights. Include an executive summary at the top and organize the content by themes."
                    },
                    {
                        "role": "user",
                        "content": f"Create an executive briefing based on these news summaries:\n\n{articles_text}\n\nExecutive Brief:"
                    }
                ],
                max_tokens=1000,
                temperature=0.4
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            return f"Executive brief unavailable due to error: {str(e)}"


class PDFGenerator:
    def __init__(self):
        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.lib.colors import HexColor
            
            self.reportlab = True
            self._setup_styles()
        except ImportError:
            self.reportlab = False
            print("Warning: ReportLab not installed. PDF generation disabled.")
    
    def _setup_styles(self):
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.colors import HexColor
        from reportlab.lib.units import inch
        
        self.styles = getSampleStyleSheet()
        
        self.styles.add(ParagraphStyle(
            name='CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=24,
            spaceAfter=20,
            textColor=HexColor('#2c3e50'),
            alignment=1  # Center
        ))
        
        self.styles.add(ParagraphStyle(
            name='CustomHeading',
            parent=self.styles['Heading2'],
            fontSize=16,
            spaceAfter=12,
            textColor=HexColor('#34495e')
        ))
        
        self.styles.add(ParagraphStyle(
            name='CustomBody',
            parent=self.styles['Normal'],
            fontSize=10,
            spaceAfter=8,
            leftIndent=12
        ))
    
    def generate_executive_brief_pdf(self, articles: List[NewsArticle], 
                                   executive_brief: str, output_path: str):
        if not self.reportlab:
            self._generate_text_brief(articles, executive_brief, output_path.replace('.pdf', '.txt'))
            return
        
        from reportlab.lib.pagesizes import letter
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.lib.units import inch
        
        doc = SimpleDocTemplate(output_path, pagesize=letter)
        story = []
        
        # Header
        date_str = datetime.now().strftime("%B %d, %Y")
        title = f"<font name='Helvetica-Bold'>Executive Daily Brief</font><br/><font name='Helvetica' size=12>{date_str}</font>"
        story.append(Paragraph(title, self.styles['CustomTitle']))
        story.append(Spacer(1, 20))
        
        # Executive Summary
        story.append(Paragraph("Executive Summary", self.styles['CustomHeading']))
        story.append(Paragraph(executive_brief, self.styles['Normal']))
        story.append(Spacer(1, 20))
        
        # Article Summaries
        story.append(Paragraph("Top Headlines", self.styles['CustomHeading']))
        
        for i, article in enumerate(articles, 1):
            story.append(Paragraph(f"{i}. {article.title}", self.styles['CustomHeading']))
            story.append(Paragraph(f"<b>Source:</b> {article.source}", self.styles['CustomBody']))
            story.append(Paragraph(article.summary, self.styles['Normal']))
            story.append(Spacer(1, 12))
        
        doc.build(story)
    
    def _generate_text_brief(self, articles: List[NewsArticle], executive_brief: str, output_path: str):
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("=" * 60 + "\n")
            f.write(f"EXECUTIVE DAILY BRIEF\n")
            f.write(f"Generated: {datetime.now().strftime('%B %d, %Y %I:%M %p')}\n")
            f.write("=" * 60 + "\n\n")
            
            f.write("EXECUTIVE SUMMARY\n")
            f.write("-" * 20 + "\n")
            f.write(executive_brief + "\n\n")
            
            f.write("TOP HEADLINES\n")
            f.write("-" * 15 + "\n")
            
            for i, article in enumerate(articles, 1):
                f.write(f"{i}. {article.title}\n")
                f.write(f"   Source: {article.source}\n")
                f.write(f"   {article.summary}\n\n")


class HeadlessNewsBot:
    def __init__(self, openai_api_key: str):
        self.openai_api_key = openai_key
        self.extractor = ContentExtractor()
        self.summarizer = AISummarizer(openai_key)
        self.pdf_generator = PDFGenerator()
        
        # Configure news sources
        self.news_sources = [
            NewsSource(
                name="BBC News",
                url="https://www.bbc.com/news",
                headline_selectors=[
                    '[data-testid="headline"]',
                    'a[data-testid="internal-link"]',
                    '.gs-c-promo-heading'
                ],
                content_selector='article',
                title_selector='h1'
            ),
            NewsSource(
                name="TechCrunch",
                url="https://techcrunch.com/",
                headline_selectors=[
                    '.post-block__title__link',
                    'a.post-block__title__link',
                    '.post-title a'
                ],
                content_selector='article',
                title_selector='h1'
            ),
            NewsSource(
                name="Reuters",
                url="https://www.reuters.com/",
                headline_selectors=[
                    '[data-testid="Heading"]',
                    'a[data-testid="Heading"]',
                    '.story-title a'
                ],
                content_selector='article',
                title_selector='h1'
            )
        ]
    
    async def run(self, max_articles_per_source: int = 5, output_dir: str = "briefs"):
        all_articles = []
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                viewport={'width': 1920, 'height': 1080}
            )
            
            page = await context.new_page()
            
            for source in self.news_sources:
                print(f"Processing {source.name}...")
                
                try:
                    headlines = await self.extractor.extract_headlines(page, source)
                    print(f"  Found {len(headlines)} headlines")
                    
                    source_articles = []
                    for headline in headlines[:max_articles_per_source]:
                        try:
                            article = await self.extractor.extract_article_content(page, headline)
                            if article:
                                article.summary = self.summarizer.summarize_article(article)
                                source_articles.append(article)
                                print(f"  ✓ Processed: {article.title[:50]}...")
                        except Exception as e:
                            print(f"  ✗ Error processing article: {e}")
                    
                    all_articles.extend(source_articles)
                    print(f"  Successfully processed {len(source_articles)} articles")
                    
                except Exception as e:
                    print(f"  ✗ Error processing {source.name}: {e}")
            
            await browser.close()
        
        if not all_articles:
            print("No articles were successfully processed.")
            return
        
        # Sort articles by summary quality (length and completeness)
        all_articles.sort(key=lambda x: len(x.summary), reverse=True)
        
        # Create executive brief
        executive_brief = self.summarizer.create_executive_brief(all_articles[:10])
        
        # Generate PDF
        os.makedirs(output_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_path = os.path.join(output_dir, f"executive_brief_{timestamp}.pdf")
        
        self.pdf_generator.generate_executive_brief_pdf(
            all_articles[:10], executive_brief, pdf_path
        )
        
        print(f"\n✓ Executive brief generated: {pdf_path}")
        print(f"✓ Processed {len(all_articles)} articles from {len(self.news_sources)} sources")
        
        return pdf_path, all_articles


async def main():
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        print("Error: OPENAI_API_KEY environment variable is required")
        return
    
    bot = HeadlessNewsBot(api_key)
    
    try:
        pdf_path, articles = await bot.run()
        print(f"\n📰 Brief generated successfully!")
        print(f"📄 File: {pdf_path}")
        print(f"📊 Articles processed: {len(articles)}")
        
    except Exception as e:
        print(f"Error: {e}")


if __name__ == '__main__':
    asyncio.run(main())
