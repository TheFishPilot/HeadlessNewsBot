import asyncio
import os
import json
from datetime import datetime
from pathlib import Path
from news_bot import HeadlessNewsBot


class NewsBotTester:
    def __init__(self, openai_api_key: str, output_dir: str = "test_results"):
        self.bot = HeadlessNewsBot(openai_api_key)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.test_results = {}
    
    async def test_single_source(self, source_name: str, max_articles: int = 3):
        """Test extraction from a single news source"""
        print(f"\n{'='*60}")
        print(f"Testing {source_name}")
        print(f"{'='*60}")
        
        # Find the source
        source = None
        for s in self.bot.news_sources:
            if s.name == source_name:
                source = s
                break
        
        if not source:
            print(f"Source '{source_name}' not found")
            return False
        
        test_result = {
            'source': source_name,
            'timestamp': datetime.now().isoformat(),
            'headlines_found': 0,
            'articles_processed': 0,
            'successful_articles': 0,
            'errors': []
        }
        
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(
                    user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                    viewport={'width': 1920, 'height': 1080}
                )
                page = await context.new_page()
                
                # Extract headlines
                headlines = await self.bot.extractor.extract_headlines(page, source)
                test_result['headlines_found'] = len(headlines)
                print(f"  Found {len(headlines)} headlines")
                
                # Process articles
                for i, headline in enumerate(headlines[:max_articles]):
                    print(f"  Processing article {i+1}: {headline['title'][:50]}...")
                    
                    try:
                        article = await self.bot.extractor.extract_article_content(page, headline)
                        if article:
                            article.summary = self.bot.summarizer.summarize_article(article)
                            test_result['successful_articles'] += 1
                            print(f"    ✓ Success - Summary: {article.summary[:100]}...")
                        else:
                            test_result['errors'].append(f"Failed to extract content for: {headline['title']}")
                            print(f"    ✗ Failed to extract content")
                    except Exception as e:
                        test_result['errors'].append(f"Error processing {headline['title']}: {str(e)}")
                        print(f"    ✗ Error: {e}")
                    
                    test_result['articles_processed'] += 1
                
                await browser.close()
                
        except Exception as e:
            test_result['errors'].append(f"Overall error: {str(e)}")
            print(f"  ✗ Overall error: {e}")
            return False
        
        success_rate = test_result['successful_articles'] / max(test_result['articles_processed'], 1)
        test_result['success_rate'] = success_rate
        
        print(f"\nResults for {source_name}:")
        print(f"  Headlines found: {test_result['headlines_found']}")
        print(f"  Articles processed: {test_result['articles_processed']}")
        print(f"  Successful articles: {test_result['successful_articles']}")
        print(f"  Success rate: {success_rate:.1%}")
        
        if test_result['errors']:
            print(f"  Errors: {len(test_result['errors'])}")
            for error in test_result['errors']:
                print(f"    - {error}")
        
        self.test_results[source_name] = test_result
        return success_rate > 0.5
    
    async def test_all_sources(self, max_articles: int = 3):
        """Test all configured news sources"""
        print(f"\n🧪 Testing All News Sources")
        print(f"Maximum {max_articles} articles per source")
        
        sources = [s.name for s in self.bot.news_sources]
        results = {}
        
        for source in sources:
            success = await self.test_single_source(source, max_articles)
            results[source] = success
        
        # Generate summary report
        self.generate_test_report()
        
        return results
    
    async def test_full_pipeline(self, max_articles_per_source: int = 2):
        """Test the complete pipeline with all sources"""
        print(f"\n🚀 Testing Full Pipeline")
        print(f"Maximum {max_articles_per_source} articles per source")
        
        try:
            pdf_path, articles = await self.bot.run(
                max_articles_per_source=max_articles_per_source,
                output_dir=str(self.output_dir)
            )
            
            print(f"\n✅ Full pipeline test successful!")
            print(f"📄 PDF generated: {pdf_path}")
            print(f"📊 Total articles processed: {len(articles)}")
            
            # Print article summary
            sources = {}
            for article in articles:
                if article.source not in sources:
                    sources[article.source] = 0
                sources[article.source] += 1
            
            print("\nArticles by source:")
            for source, count in sources.items():
                print(f"  {source}: {count} articles")
            
            return True
            
        except Exception as e:
            print(f"\n❌ Full pipeline test failed: {e}")
            return False
    
    def generate_test_report(self):
        """Generate a detailed test report"""
        report_path = self.output_dir / f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        report = {
            'timestamp': datetime.now().isoformat(),
            'test_results': self.test_results,
            'summary': {
                'total_sources': len(self.test_results),
                'successful_sources': sum(1 for r in self.test_results.values() if r['success_rate'] > 0.5),
                'total_headlines': sum(r['headlines_found'] for r in self.test_results.values()),
                'total_articles': sum(r['articles_processed'] for r in self.test_results.values()),
                'successful_articles': sum(r['successful_articles'] for r in self.test_results.values())
            }
        }
        
        # Calculate overall success rate
        total_processed = sum(r['articles_processed'] for r in self.test_results.values())
        if total_processed > 0:
            report['summary']['overall_success_rate'] = report['summary']['successful_articles'] / total_processed
        else:
            report['summary']['overall_success_rate'] = 0
        
        try:
            with open(report_path, 'w') as f:
                json.dump(report, f, indent=2)
            
            print(f"\n📋 Test report saved: {report_path}")
            
            # Print summary
            summary = report['summary']
            print(f"\n📊 Test Summary:")
            print(f"  Sources tested: {summary['successful_sources']}/{summary['total_sources']}")
            print(f"  Overall success rate: {summary['overall_success_rate']:.1%}")
            print(f"  Articles processed: {summary['total_articles']}")
            print(f"  Articles successful: {summary['successful_articles']}")
            
        except Exception as e:
            print(f"Error saving report: {e}")
    
    async def test_specific_urls(self, urls: list):
        """Test specific article URLs"""
        print(f"\n🔗 Testing Specific URLs")
        print(f"Testing {len(urls)} URLs")
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                viewport={'width': 1920, 'height': 1080}
            )
            page = await context.new_page()
            
            results = []
            
            for i, url in enumerate(urls, 1):
                print(f"\n{i}/{len(urls)}: {url}")
                
                headline = {'url': url, 'title': 'Test Article', 'source': 'Test'}
                
                try:
                    article = await self.bot.extractor.extract_article_content(page, headline)
                    if article:
                        article.summary = self.bot.summarizer.summarize_article(article)
                        results.append({
                            'url': url,
                            'success': True,
                            'title': article.title,
                            'content_length': len(article.content),
                            'summary': article.summary
                        })
                        print(f"  ✓ Success - {article.title[:50]}...")
                    else:
                        results.append({
                            'url': url,
                            'success': False,
                            'error': 'Failed to extract content'
                        })
                        print(f"  ✗ Failed to extract content")
                        
                except Exception as e:
                    results.append({
                        'url': url,
                        'success': False,
                        'error': str(e)
                    })
                    print(f"  ✗ Error: {e}")
            
            await browser.close()
            
            # Save URL test results
            url_report_path = self.output_dir / f"url_test_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(url_report_path, 'w') as f:
                json.dump(results, f, indent=2)
            
            print(f"\n📋 URL test results saved: {url_report_path}")
            
            successful = sum(1 for r in results if r['success'])
            print(f"\n📊 URL Test Summary: {successful}/{len(urls)} successful")
            
            return results


async def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Headless News Bot Tester')
    parser.add_argument('test_type', choices=['all', 'single', 'full', 'urls'],
                       help='Type of test to run')
    parser.add_argument('--source', help='Source name for single source test')
    parser.add_argument('--max-articles', type=int, default=3,
                       help='Maximum articles to test per source')
    parser.add_argument('--output-dir', default='test_results',
                       help='Output directory for test results')
    parser.add_argument('--urls', nargs='+',
                       help='URLs to test (for urls test type)')
    
    args = parser.parse_args()
    
    # Check API key
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        print("Error: OPENAI_API_KEY environment variable is required")
        return
    
    # Create tester
    tester = NewsBotTester(api_key, args.output_dir)
    
    # Add missing import for async_playwright
    from playwright.async_api import async_playwright
    tester.async_playwright = async_playwright
    
    # Run tests
    if args.test_type == 'all':
        await tester.test_all_sources(args.max_articles)
    elif args.test_type == 'single':
        if not args.source:
            print("Error: --source required for single source test")
            return
        await tester.test_single_source(args.source, args.max_articles)
    elif args.test_type == 'full':
        await tester.test_full_pipeline(args.max_articles)
    elif args.test_type == 'urls':
        if not args.urls:
            print("Error: --urls required for URL testing")
            return
        await tester.test_specific_urls(args.urls)


if __name__ == '__main__':
    asyncio.run(main())
