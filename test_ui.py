# Selenium end-to-end: pip install selenium, start both servers, then: python test_ui.py
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
d=webdriver.Chrome(); w=WebDriverWait(d,20); d.get("http://localhost:5173/#signup")
w.until(lambda d:d.find_element(By.TAG_NAME,"form"))
f=d.find_elements(By.CSS_SELECTOR,"form input")
for el,v in zip(f,["Test User",f"t{int(time.time())}@demo.in","secret123"]): el.send_keys(v)
d.find_element(By.CSS_SELECTOR,"input[type=checkbox]").click(); d.find_element(By.XPATH,"//button[text()='Create account']").click()
w.until(lambda d:d.find_element(By.XPATH,"//button[text()=\"I'm stuck\"]")).click()
w.until(lambda d:d.find_element(By.CSS_SELECTOR,'.routeline')); w.until(lambda d:d.find_element(By.XPATH,"//button[contains(.,'Accept route')]")); print("PASS"); d.quit()
