# Getting Started with Tavily Search Testing

## 🎯 Quick Start (60 seconds)

### Step 1: Install Dependencies
```bash
pip install requests
```

### Step 2: Test YOUR Query
```bash
python interactive_test.py
```

Enter any question you want to test, like:
- "What are the benefits of renewable energy?"
- "How does blockchain technology work?"
- "What is the latest research on climate change?"

### Step 3: Review Results
The tool will show you 7 different configurations and help you pick the best one!

---

## 🤔 Which Tool Should I Use?

### 🌟 Use `interactive_test.py` if you want to:
- Test your own specific queries
- See how different configurations affect YOUR use case
- Get personalized recommendations
- Compare answer quality side-by-side

**→ Best for: First-time users and testing specific queries**

---

### 📊 Use `compare_configs.py` if you want to:
- See detailed technical comparison
- Analyze response sizes
- Understand raw_content impact
- Deep dive into performance metrics

**→ Best for: Technical analysis and optimization**

---

### 🧪 Use `test_tavily_search.py` if you want to:
- Test all 9 configurations systematically
- Save results to JSON for analysis
- Run automated testing
- Compare multiple configurations at once

**→ Best for: Comprehensive testing and automation**

---

### ⚡ Use `simple_test.py` if you want to:
- Quick demo of basic vs advanced
- See code examples
- Understand the API basics
- Get started quickly

**→ Best for: Quick demos and learning**

---

### 🔧 Use `test_tavily_curl.sh` if you want to:
- Test without Python
- Quick command-line testing
- Debug API calls
- See raw JSON responses

**→ Best for: Command-line users and debugging**

---

## 💡 Recommended Workflow

### For First-Time Users:
1. **Start with:** `interactive_test.py`
   - Test 2-3 of your real queries
   - Note which configuration works best

2. **Then try:** `simple_test.py`
   - See the code implementation
   - Understand how to integrate

3. **Finally:** Implement in your application!

---

### For Advanced Users:
1. **Run:** `compare_configs.py`
   - Get detailed metrics
   - Analyze response sizes

2. **Run:** `test_tavily_search.py` (comprehensive mode)
   - Test all configurations
   - Save results for analysis

3. **Optimize:** Based on your specific needs

---

## 🎓 Understanding the Results

### Key Metrics to Watch:

#### 1. **Answer Quality** (Most Important!)
Compare the "ANSWER" sections across configurations:
- **Basic**: Quick, concise answers (224 chars)
- **Advanced**: Detailed, comprehensive answers (1200+ chars)

Which is better for your use case?

#### 2. **Response Time**
- **Basic**: ~1-2 seconds
- **Advanced**: ~2-3 seconds

Does the extra second matter for your application?

#### 3. **Response Size**
- **Without raw_content**: 3-8 KB (perfect for AI agents)
- **With raw_content**: 50-100 KB (10-20x larger!)

Only use raw_content if you need full page analysis.

#### 4. **Credits Used**
- **Basic**: 1 credit per request
- **Advanced**: 2 credits per request

Calculate your expected volume:
- 1,000 basic searches = 1,000 credits (FREE on free tier!)
- 1,000 advanced searches = 2,000 credits ($16 on pay-as-you-go)

---

## 🎯 Decision Matrix

| Your Need | Recommended Config | Credits | Why? |
|-----------|-------------------|---------|------|
| Quick answers for simple questions | Basic + Answer | 1 | Fast, cheap, sufficient |
| Complex research questions | Advanced + Answer + Chunks | 2 | Better accuracy and detail |
| High volume (1000+ queries/day) | Basic + Answer | 1 | Cost-effective |
| Critical accuracy needed | Advanced + Answer + Chunks | 2 | Best quality |
| Need full page content | Basic + Raw Content | 1 | Full content, lower cost |
| Deep content analysis | Advanced + Raw Content | 2 | Best of both worlds |

---

## 📝 Example Results from Interactive Test

When you run `interactive_test.py` with the query:
**"How does artificial intelligence learn from data?"**

### Config #2 (Basic + Answer) - 1 credit:
```
Answer (224 chars):
"Artificial intelligence learns from data by adjusting its 
parameters through algorithms, primarily using gradient descent, 
to improve its predictions and decisions."

Response Time: 1.83s
Response Size: 3.1 KB
```

### Config #4 (Advanced + Answer) - 2 credits:
```
Answer (1227 chars):
"Artificial intelligence learns from data by using machine‑learning 
algorithms that ingest a set of examples—often called training 
data—and iteratively adjust internal parameters to capture patterns, 
relationships, or rules hidden in those examples; in supervised 
learning the data are labeled so the model can directly map inputs 
to desired outputs, while in unsupervised learning the model 
discovers structure..."

Response Time: 3.07s
Response Size: 3.8 KB
```

**Notice:** Advanced gives much more detail (5x longer answer) for 2x the cost!

---

## ✅ Best Practices

### DO:
- ✅ Test your actual queries before committing
- ✅ Start with basic search (1 credit)
- ✅ Keep `include_raw_content: false` for AI agents
- ✅ Use 3-5 max_results (optimal balance)
- ✅ Cache results to avoid duplicate searches
- ✅ Monitor your credit usage

### DON'T:
- ❌ Use raw_content unless you specifically need it
- ❌ Request 10+ results (diminishing returns)
- ❌ Use advanced for every simple question
- ❌ Forget to test with real queries first
- ❌ Skip the answer field (it's gold for AI agents!)

---

## 🚀 Next Steps

### 1. Run Your First Test
```bash
python interactive_test.py
```

### 2. Try Your Real Queries
Test 3-5 questions that represent your actual use case

### 3. Pick Your Configuration
Based on the results, choose basic or advanced

### 4. Integrate into Your App
Use the code examples from `simple_test.py`

### 5. Monitor and Optimize
Track performance and adjust as needed

---

## 💰 Cost Calculator

### Free Tier (1,000 credits/month):
- 1,000 basic searches, OR
- 500 advanced searches, OR
- Mix of both!

### Example Workloads:

**Scenario 1: Customer Support Bot**
- 500 queries/day
- Basic search (1 credit each)
- Monthly: 15,000 credits = $120/month

**Scenario 2: Research Assistant**
- 100 queries/day
- Advanced search (2 credits each)
- Monthly: 6,000 credits = $48/month

**Scenario 3: Mixed Usage**
- 300 basic + 100 advanced per day
- Monthly: 15,000 credits = $120/month

---

## 🆘 Troubleshooting

### "TypeError: object of type 'NoneType' has no len()"
This is fixed in the latest version. Re-download the scripts.

### "Authentication Failed"
Check your API key in the script. Get one at: https://app.tavily.com

### "Slow Responses"
- Try basic search instead of advanced
- Reduce max_results
- Check your internet connection

### "Rate Limited"
Free tier has rate limits. Upgrade plan or add delays between requests.

---

## 📚 Additional Resources

- **QUICK_REFERENCE.md** - Complete configuration guide
- **README.md** - Detailed documentation
- **Tavily Docs** - https://docs.tavily.com
- **Get API Key** - https://app.tavily.com

---

## 🎉 You're Ready!

Run this command and start testing:
```bash
python interactive_test.py
```

Happy searching! 🚀
