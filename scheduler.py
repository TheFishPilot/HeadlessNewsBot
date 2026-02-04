import schedule
import time
import asyncio
import os
import logging
from datetime import datetime
from pathlib import Path
from news_bot import HeadlessNewsBot


class NewsScheduler:
    def __init__(self, openai_api_key: str, output_dir: str = "briefs", log_dir: str = "logs"):
        self.bot = HeadlessNewsBot(openai_api_key)
        self.output_dir = Path(output_dir)
        self.log_dir = Path(log_dir)
        
        # Create directories
        self.output_dir.mkdir(exist_ok=True)
        self.log_dir.mkdir(exist_ok=True)
        
        # Setup logging
        self.setup_logging()
        self.logger = logging.getLogger(__name__)
        
        # Configuration
        self.max_articles_per_source = 5
        self.send_email = False
        self.recipient_email = None
    
    def setup_logging(self):
        log_file = self.log_dir / f"news_bot_{datetime.now().strftime('%Y%m%d')}.log"
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler()
            ]
        )
    
    async def run_daily_briefing(self):
        """Run the news briefing and handle errors"""
        self.logger.info("Starting daily news briefing...")
        
        try:
            pdf_path, articles = await self.bot.run(
                max_articles_per_source=self.max_articles_per_source,
                output_dir=str(self.output_dir)
            )
            
            self.logger.info(f"Successfully generated brief: {pdf_path}")
            self.logger.info(f"Processed {len(articles)} articles")
            
            # Send email if configured
            if self.send_email and self.recipient_email:
                await self.send_email_notification(pdf_path, articles)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error generating daily briefing: {e}")
            return False
    
    async def send_email_notification(self, pdf_path: str, articles):
        """Send email with the generated brief (placeholder)"""
        # This would require SMTP setup
        self.logger.info(f"Email notification would be sent to {self.recipient_email}")
        self.logger.info(f"Attachment: {pdf_path}")
        pass
    
    def run_scheduled_job(self):
        """Wrapper for running async job in scheduler"""
        asyncio.run(self.run_daily_briefing())
    
    def schedule_daily_run(self, time_str: str = "08:00"):
        """Schedule daily run at specified time"""
        schedule.every().day.at(time_str).do(self.run_scheduled_job)
        self.logger.info(f"Scheduled daily briefing at {time_str}")
    
    def schedule_hourly_run(self):
        """Schedule hourly run for testing"""
        schedule.every().hour.do(self.run_scheduled_job)
        self.logger.info("Scheduled hourly briefing")
    
    def schedule_interval_run(self, minutes: int = 30):
        """Schedule run every N minutes"""
        schedule.every(minutes).minutes.do(self.run_scheduled_job)
        self.logger.info(f"Scheduled briefing every {minutes} minutes")
    
    def start_scheduler(self, run_immediately: bool = False):
        """Start the scheduler loop"""
        self.logger.info("Starting news bot scheduler...")
        
        if run_immediately:
            self.logger.info("Running immediate briefing...")
            self.run_scheduled_job()
        
        while True:
            schedule.run_pending()
            time.sleep(60)  # Check every minute
    
    def setup_schedule(self, 
                      run_immediately: bool = False,
                      schedule_type: str = "daily",
                      time_str: str = "08:00",
                      interval_minutes: int = 30):
        """Setup scheduling configuration"""
        
        if schedule_type == "daily":
            self.schedule_daily_run(time_str)
        elif schedule_type == "hourly":
            self.schedule_hourly_run()
        elif schedule_type == "interval":
            self.schedule_interval_run(interval_minutes)
        else:
            raise ValueError(f"Invalid schedule_type: {schedule_type}")
        
        return self.start_scheduler(run_immediately)
    
    def get_upcoming_runs(self) -> list:
        """Get list of upcoming scheduled runs"""
        jobs = []
        for job in schedule.jobs:
            jobs.append({
                'job': str(job.job_func),
                'next_run': job.next_run,
                'interval': job.interval
            })
        return jobs
    
    def cancel_all_jobs(self):
        """Cancel all scheduled jobs"""
        schedule.clear()
        self.logger.info("All scheduled jobs cancelled")
    
    def configure_email(self, smtp_host: str, smtp_port: int, 
                       username: str, password: str, recipient: str):
        """Configure email settings"""
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.smtp_username = username
        self.smtp_password = password
        self.recipient_email = recipient
        self.send_email = True
        
        self.logger.info(f"Email configured for recipient: {recipient}")


class ConfigurationManager:
    def __init__(self, config_file: str = "config.json"):
        self.config_file = Path(config_file)
        self.config = self.load_config()
    
    def load_config(self) -> dict:
        """Load configuration from file"""
        default_config = {
            "openai_api_key": os.getenv('OPENAI_API_KEY', ''),
            "output_dir": "briefs",
            "log_dir": "logs",
            "max_articles_per_source": 5,
            "schedule": {
                "type": "daily",
                "time": "08:00",
                "interval_minutes": 30,
                "run_immediately": False
            },
            "email": {
                "enabled": False,
                "smtp_host": "",
                "smtp_port": 587,
                "username": "",
                "password": "",
                "recipient": ""
            },
            "news_sources": [
                {
                    "name": "BBC News",
                    "enabled": True
                },
                {
                    "name": "TechCrunch", 
                    "enabled": True
                },
                {
                    "name": "Reuters",
                    "enabled": True
                }
            ]
        }
        
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r') as f:
                    loaded_config = json.load(f)
                    return {**default_config, **loaded_config}
            except Exception as e:
                print(f"Error loading config file: {e}")
        
        return default_config
    
    def save_config(self):
        """Save configuration to file"""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            print(f"Error saving config file: {e}")
    
    def get(self, key_path: str, default=None):
        """Get configuration value by dot notation"""
        keys = key_path.split('.')
        value = self.config
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        
        return value
    
    def set(self, key_path: str, value):
        """Set configuration value by dot notation"""
        keys = key_path.split('.')
        config = self.config
        
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        
        config[keys[-1]] = value
        self.save_config()


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Headless News Bot Scheduler')
    parser.add_argument('--config', default='config.json', help='Configuration file')
    parser.add_argument('--schedule', choices=['daily', 'hourly', 'interval'], default='daily',
                       help='Schedule type')
    parser.add_argument('--time', default='08:00', help='Daily run time (HH:MM)')
    parser.add_argument('--interval', type=int, default=30, help='Interval in minutes for interval mode')
    parser.add_argument('--run-now', action='store_true', help='Run immediately before scheduling')
    parser.add_argument('--test', action='store_true', help='Test run without scheduling')
    
    args = parser.parse_args()
    
    # Load configuration
    config_manager = ConfigurationManager(args.config)
    
    # Override config with command line args
    if args.schedule:
        config_manager.set('schedule.type', args.schedule)
    if args.time:
        config_manager.set('schedule.time', args.time)
    if args.interval:
        config_manager.set('schedule.interval_minutes', args.interval)
    if args.run_now:
        config_manager.set('schedule.run_immediately', True)
    
    # Get API key
    api_key = config_manager.get('openai_api_key')
    if not api_key:
        print("Error: OpenAI API key required. Set OPENAI_API_KEY environment variable or configure in config.json")
        return
    
    # Create scheduler
    scheduler = NewsScheduler(
        api_key=api_key,
        output_dir=config_manager.get('output_dir', 'briefs'),
        log_dir=config_manager.get('log_dir', 'logs')
    )
    
    # Configure email if enabled
    if config_manager.get('email.enabled', False):
        scheduler.configure_email(
            smtp_host=config_manager.get('email.smtp_host'),
            smtp_port=config_manager.get('email.smtp_port', 587),
            username=config_manager.get('email.username'),
            password=config_manager.get('email.password'),
            recipient=config_manager.get('email.recipient')
        )
    
    # Set article limits
    scheduler.max_articles_per_source = config_manager.get('max_articles_per_source', 5)
    
    if args.test:
        print("Running test mode...")
        asyncio.run(scheduler.run_daily_briefing())
    else:
        # Setup schedule and run
        print(f"Starting scheduler with {config_manager.get('schedule.type')} schedule...")
        scheduler.setup_schedule(
            run_immediately=config_manager.get('schedule.run_immediately', False),
            schedule_type=config_manager.get('schedule.type', 'daily'),
            time_str=config_manager.get('schedule.time', '08:00'),
            interval_minutes=config_manager.get('schedule.interval_minutes', 30)
        )


if __name__ == '__main__':
    main()
