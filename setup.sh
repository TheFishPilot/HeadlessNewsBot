#!/bin/bash

# Headless News Bot Setup Script

echo "🤖 Setting up Headless News Bot..."

# Check Python version
python_version=$(python3 --version 2>&1 | grep -o '3\.[0-9]*')
if [[ -z $python_version ]]; then
    echo "❌ Error: Python 3.7+ required"
    exit 1
fi

echo "✅ Python version: $(python3 --version)"

# Create virtual environment
echo "📦 Creating virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Install dependencies
echo "📥 Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Install Playwright browsers
echo "🌐 Installing Playwright browsers..."
playwright install

# Check environment variables
echo "🔧 Checking configuration..."

if [ -z "$OPENAI_API_KEY" ]; then
    echo "⚠️  Warning: OPENAI_API_KEY not set"
    echo "   Set it with: export OPENAI_API_KEY=your-key"
else
    echo "✅ OPENAI_API_KEY is set"
fi

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p briefs logs test_results

# Test installation
echo "🧪 Testing installation..."
python -c "import playwright; import openai; import reportlab; print('✅ All dependencies installed successfully')"

# Run a quick test
echo "🧪 Running quick test..."
python test_news_bot.py full --max-articles 1

echo ""
echo "🎉 Setup complete!"
echo ""
echo "Next steps:"
echo "1. Set your OpenAI API key: export OPENAI_API_KEY=your-key"
echo "2. Test the bot: python test_news_bot.py single --source 'BBC News'"
echo "3. Generate a brief: python news_bot.py"
echo "4. Schedule daily runs: python scheduler.py --schedule daily --time 08:00"
echo ""
echo "📖 For more info, see README.md"