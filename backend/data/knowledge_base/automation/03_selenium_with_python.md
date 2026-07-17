# Selenium WebDriver with Python

## 1. Setup

```bash
pip install selenium webdriver-manager pytest-selenium
```

```python
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

# Auto-manage driver
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()))

# Options
options = webdriver.ChromeOptions()
options.add_argument("--headless")          # No browser UI
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--window-size=1920,1080")

driver = webdriver.Chrome(options=options)
driver.get("http://localhost:3000")
print(driver.title)
driver.quit()
```

---

## 2. Locators

```python
from selenium.webdriver.common.by import By

# Find single element
el = driver.find_element(By.ID, "nav-learn")
el = driver.find_element(By.CLASS_NAME, "topic-card")
el = driver.find_element(By.CSS_SELECTOR, "button[data-topic='dsa']")
el = driver.find_element(By.XPATH, "//button[contains(text(),'DSA')]")
el = driver.find_element(By.TAG_NAME, "textarea")

# Find multiple elements
cards = driver.find_elements(By.CSS_SELECTOR, ".topic-card")
print(f"Found {len(cards)} topic cards")

# Best practice: prefer CSS selectors or IDs
# Avoid brittle XPath expressions
```

---

## 3. Waits

```python
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

# Explicit wait (preferred)
wait = WebDriverWait(driver, timeout=10)

# Wait for element to be visible
el = wait.until(EC.visibility_of_element_located((By.ID, "chat-input")))

# Wait for element to be clickable
btn = wait.until(EC.element_to_be_clickable((By.ID, "send-btn")))
btn.click()

# Wait for text to appear
wait.until(EC.text_to_be_present_in_element(
    (By.ID, "response-area"), "Python"
))

# Custom wait condition
def response_streaming_complete(driver):
    cursor = driver.find_elements(By.CSS_SELECTOR, ".streaming-cursor")
    return len(cursor) == 0  # True when cursor gone

wait.until(response_streaming_complete)

# Timeout handling
try:
    el = wait.until(EC.presence_of_element_located((By.ID, "missing-id")))
except TimeoutException:
    print("Element did not appear within 10 seconds")
```

---

## 4. Page Object Model (POM)

```python
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

class BasePage:
    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, 10)

    def click(self, by, value):
        el = self.wait.until(EC.element_to_be_clickable((by, value)))
        el.click()

    def type_text(self, by, value, text):
        el = self.wait.until(EC.visibility_of_element_located((by, value)))
        el.clear()
        el.send_keys(text)

    def get_text(self, by, value) -> str:
        el = self.wait.until(EC.visibility_of_element_located((by, value)))
        return el.text

class LearnPage(BasePage):
    # Locators
    NAV_LEARN = (By.ID, "nav-learn")
    TOPIC_DSA = (By.CSS_SELECTOR, "[data-topic='dsa']")
    CHAT_INPUT = (By.ID, "learn-input")
    SEND_BTN = (By.ID, "learn-send")
    RESPONSE_AREA = (By.CSS_SELECTOR, ".chat-messages")

    def navigate(self):
        self.click(*self.NAV_LEARN)
        self.wait.until(EC.url_contains("/learn"))

    def select_topic(self, topic: str):
        self.click(By.CSS_SELECTOR, f"[data-topic='{topic}']")

    def send_message(self, message: str):
        self.type_text(*self.CHAT_INPUT, message)
        self.click(*self.SEND_BTN)

    def wait_for_response(self, timeout: int = 30) -> str:
        long_wait = WebDriverWait(self.driver, timeout)
        long_wait.until(lambda d: not d.find_elements(
            By.CSS_SELECTOR, ".streaming-cursor"
        ))
        messages = self.driver.find_elements(
            By.CSS_SELECTOR, ".chat-message.assistant"
        )
        return messages[-1].text if messages else ""

# Usage in tests
import pytest

@pytest.fixture
def learn_page(driver):
    page = LearnPage(driver)
    page.navigate()
    return page

def test_dsa_chat(learn_page):
    learn_page.select_topic("dsa")
    learn_page.send_message("What is Big O notation?")
    response = learn_page.wait_for_response(timeout=60)
    assert "O(n)" in response or "complexity" in response.lower()
```

---

## 5. Full E2E Test Example

```python
import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

@pytest.fixture(scope="session")
def driver():
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--window-size=1280,900")
    d = webdriver.Chrome(options=options)
    d.get("http://localhost:3000")
    yield d
    d.quit()

class TestPythonLearningHub:
    def test_page_title(self, driver):
        assert "Python Learning Hub" in driver.title

    def test_sidebar_navigation(self, driver):
        tabs = ["nav-chat", "nav-learn", "nav-quiz", "nav-knowledge"]
        for tab_id in tabs:
            btn = driver.find_element(By.ID, tab_id)
            assert btn.is_displayed()

    def test_learn_tab_shows_topics(self, driver):
        driver.find_element(By.ID, "nav-learn").click()
        cards = WebDriverWait(driver, 10).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".topic-card"))
        )
        assert len(cards) == 6

    def test_quiz_tab_setup(self, driver):
        driver.find_element(By.ID, "nav-quiz").click()
        topic_cards = WebDriverWait(driver, 10).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, ".quiz-topic-card"))
        )
        assert len(topic_cards) >= 6
```
