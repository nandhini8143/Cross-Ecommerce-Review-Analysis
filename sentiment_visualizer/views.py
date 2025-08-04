from django.shortcuts import render
from textblob import TextBlob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from io import BytesIO
import base64
import time
import requests
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from fake_useragent import UserAgent
from bs4 import BeautifulSoup

def home(request):
    return render(request, "index.html")

def sentiment_analysis(reviews):
    sentiments = {"Positive": 0, "Negative": 0, "Neutral": 0}
    for review in reviews:
        analysis = TextBlob(review)
        if analysis.sentiment.polarity > 0:
            sentiments["Positive"] += 1
        elif analysis.sentiment.polarity < 0:
            sentiments["Negative"] += 1
        else:
            sentiments["Neutral"] += 1
    return sentiments

def scrape_amazon(product_name):
    reviews = []
    try:
        options = webdriver.ChromeOptions()
        options.add_argument("--headless")
        ua = UserAgent()
        options.add_argument(f"user-agent={ua.random}")
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

        search_url = f"https://www.amazon.in/s?k={product_name.replace(' ', '+')}"
        driver.get(search_url)
        time.sleep(2)

        product_links = driver.find_elements(By.CSS_SELECTOR, "a.a-link-normal.s-no-outline")
        product_url = next((link.get_attribute("href") for link in product_links if "/dp/" in link.get_attribute("href")), None)
        if not product_url:
            return []

        driver.get(product_url)
        time.sleep(2)

        reviews_elements = driver.find_elements(By.CSS_SELECTOR, "span[data-hook='review-body']")
        reviews = [elem.text.strip() for elem in reviews_elements[:5]]

        driver.quit()
    except Exception as e:
        print("Amazon error:", e)
    return reviews

def scrape_flipkart(product_name):
    reviews = []
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        search_url = f"https://www.flipkart.com/search?q={product_name.replace(' ', '+')}"
        response = requests.get(search_url, headers=headers)
        soup = BeautifulSoup(response.text, "html.parser")
        first_product = soup.find("a", class_="CGtC98")

        if not first_product:
            return []

        product_url = "https://www.flipkart.com" + first_product["href"]
        product_response = requests.get(product_url, headers=headers)
        product_soup = BeautifulSoup(product_response.text, "html.parser")

        review_elements = product_soup.find_all("div", class_="ZmyHeo")
        reviews = [review.text.strip() for review in review_elements[:5]]
    except Exception as e:
        print("Flipkart error:", e)
    return reviews

def analyze_reviews(request):
    if request.method == "POST":
        product_name = request.POST.get("product")

        amazon_reviews = scrape_amazon(product_name)
        flipkart_reviews = scrape_flipkart(product_name)

        amazon_summary = sentiment_analysis(amazon_reviews) if amazon_reviews else {}
        flipkart_summary = sentiment_analysis(flipkart_reviews) if flipkart_reviews else {}

        # Store in session
        request.session['product'] = product_name
        request.session['amazon_summary'] = amazon_summary
        request.session['flipkart_summary'] = flipkart_summary

        amazon_pos = amazon_summary.get("Positive", 0)
        flipkart_pos = flipkart_summary.get("Positive", 0)

        if amazon_reviews and flipkart_reviews:
            if amazon_pos > flipkart_pos:
                conclusion = "This product is best on Amazon based on positive reviews."
            elif flipkart_pos > amazon_pos:
                conclusion = "This product is best on Flipkart based on positive reviews."
            else:
                conclusion = "This product has equal positive feedback on both Amazon and Flipkart.You can choose any one of them."
        elif amazon_reviews:
            conclusion = "Reviews are available only on Amazon.I suggest to go with amazon."
        elif flipkart_reviews:
            conclusion = "Reviews are available only on Flipkart. Its suggest to go with flipkart."
        else:
            conclusion = "No reviews found on Amazon or Flipkart for this product."

        return render(request, "result.html", {
            'product': product_name,
            'amazon_reviews': amazon_reviews,
            'flipkart_reviews': flipkart_reviews,
            'amazon_summary': amazon_summary,
            'flipkart_summary': flipkart_summary,
            'conclusion': conclusion,
        })
    return render(request, "index.html")

def visualize_reviews(request):
    amazon_summary = request.session.get("amazon_summary", {})
    flipkart_summary = request.session.get("flipkart_summary", {})
    product = request.session.get("product", "Product")

    if not amazon_summary and not flipkart_summary:
        return render(request, "visualize.html", {"combined_chart": None, "product": product})

    labels = ['Positive', 'Negative', 'Neutral']
    amazon_data = [amazon_summary.get(label, 0) for label in labels]
    flipkart_data = [flipkart_summary.get(label, 0) for label in labels]

    x = range(len(labels))
    width = 0.35

    plt.figure(figsize=(8, 5))
    plt.bar([i - width/2 for i in x], amazon_data, width=width, label='Amazon', color='blue')
    plt.bar([i + width/2 for i in x], flipkart_data, width=width, label='Flipkart', color='orange')

    plt.xticks(ticks=x, labels=labels)
    plt.ylabel("Count")
    plt.title(f"Sentiment Comparison for {product}")
    plt.legend()
    plt.tight_layout()

    buf = BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    chart = base64.b64encode(buf.read()).decode('utf-8')
    buf.close()
    plt.close()

    return render(request, "visualize.html", {"combined_chart": chart, "product": product})
