const { chromium } = require('../frontend/node_modules/playwright');
const fs = require('fs');
const path = require('path');

async function capture() {
  const outputDir = path.join(__dirname, '..', 'docs', 'screenshots');
  if (!fs.existsSync(outputDir)) {
    fs.mkdirSync(outputDir, { recursive: true });
  }

  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  console.log('Navigating to login page...');
  await page.goto('http://127.0.0.1:5173/login');
  await page.waitForTimeout(1000);
  await page.screenshot({ path: path.join(outputDir, '01_login.png'), fullPage: true });

  console.log('Logging in as analyst...');
  await page.click('button:has-text("Analyst")');
  await page.waitForURL('http://127.0.0.1:5173/');
  await page.waitForTimeout(2000);

  console.log('Capturing Executive Dashboard...');
  await page.screenshot({ path: path.join(outputDir, '02_executive_dashboard.png'), fullPage: true });

  console.log('Capturing Return Analytics...');
  await page.goto('http://127.0.0.1:5173/returns');
  await page.waitForTimeout(2000);
  await page.screenshot({ path: path.join(outputDir, '03_return_analytics.png'), fullPage: true });

  console.log('Capturing Customer Risk Analytics...');
  await page.goto('http://127.0.0.1:5173/customers');
  await page.waitForTimeout(2000);
  await page.screenshot({ path: path.join(outputDir, '04_customer_risk.png'), fullPage: true });

  console.log('Capturing Fraud Cases Queue...');
  await page.goto('http://127.0.0.1:5173/cases');
  await page.waitForTimeout(2000);
  await page.screenshot({ path: path.join(outputDir, '05_fraud_cases.png'), fullPage: true });

  console.log('Capturing Investigation Detail...');
  await page.goto('http://127.0.0.1:5173/cases/1');
  await page.waitForTimeout(2000);
  await page.screenshot({ path: path.join(outputDir, '06_investigation_detail.png'), fullPage: true });

  console.log('Capturing Product Analytics...');
  await page.goto('http://127.0.0.1:5173/products');
  await page.waitForTimeout(2000);
  await page.screenshot({ path: path.join(outputDir, '07_product_analytics.png'), fullPage: true });

  console.log('Capturing Model Performance...');
  await page.goto('http://127.0.0.1:5173/model-performance');
  await page.waitForTimeout(2000);
  await page.screenshot({ path: path.join(outputDir, '08_model_performance.png'), fullPage: true });

  console.log('All screenshots captured successfully!');
  await browser.close();
}

capture().catch((err) => {
  console.error('Failed to capture screenshots:', err);
  process.exit(1);
});
