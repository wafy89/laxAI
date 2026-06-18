import { Page, expect } from '@playwright/test';

export const INPUT = 'textarea[placeholder="Type your message..."]';
export const SEND = 'button:has-text("Send")';
export const LOADING = 'text=Thinking...';

export async function sendMessage(page: Page, text: string) {
  await page.locator(INPUT).fill(text);
  await page.locator(SEND).click();
}

export async function waitForResponse(page: Page) {
  await page.waitForSelector(LOADING, { state: 'visible', timeout: 10000 }).catch(() => {});
  await page.waitForSelector(LOADING, { state: 'hidden', timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(500);
}

export function getLastAssistantMessage(page: Page) {
  // Assistant messages have justify-start on the wrapper; user messages have justify-end
  const messages = page.locator('.chat-message-enter:not(.justify-end) p.whitespace-pre-wrap');
  return messages.last();
}

export function getLastUserMessage(page: Page) {
  const messages = page.locator('.chat-message-enter.justify-end p.whitespace-pre-wrap');
  return messages.last();
}

export async function hasNeedsInfo(page: Page): Promise<boolean> {
  return await page.locator('text=need answer').isVisible({ timeout: 5000 }).catch(() => false);
}

export async function clickNeedsInfoBanner(page: Page) {
  await page.locator('text=need answer').click();
  await expect(page.locator('h2:has-text("Additional information needed")')).toBeVisible();
}

export async function fillNeedsInfoAnswers(page: Page, answers: string[]) {
  const textareas = page.locator('textarea[placeholder="Type your answer..."]');
  const count = await textareas.count();
  for (let i = 0; i < Math.min(count, answers.length); i++) {
    await textareas.nth(i).fill(answers[i]);
  }
  await page.locator('button:has-text("Submit")').click();
}

export async function newSession(page: Page) {
  const sessionButton = page.locator('button').filter({ has: page.locator('span.max-w-\\[200px\\]') });
  if (await sessionButton.isVisible()) {
    await sessionButton.click();
    await page.locator('button:has-text("New Chat")').click();
    // Wait for URL to change or input to be ready
    await page.waitForSelector(INPUT, { timeout: 10000 }).catch(() => {});
  }
}

export async function switchToSession(page: Page, title: string) {
  const sessionButton = page.locator('button').filter({ has: page.locator('span.max-w-\\[200px\\]') });
  if (await sessionButton.isVisible()) {
    await sessionButton.click();
    await page.locator(`text=${title}`).first().click();
    await page.waitForTimeout(500);
  }
}

export async function clearSession(page: Page) {
  const clearButton = page.locator('button[title="Clear chat messages"]');
  if (await clearButton.isEnabled()) {
    await clearButton.click();
    await page.waitForTimeout(300);
  }
}

export async function login(page: Page, email: string, password: string) {
  await page.goto('/login');
  await page.locator('input#email').fill(email);
  await page.locator('input#password').fill(password);
  await page.locator('button:has-text("Sign in")').click();
  await page.waitForURL('/chat', { timeout: 10000 });
}

export async function waitForChatReady(page: Page) {
  await page.goto('/chat');
  await page.waitForSelector(INPUT, { timeout: 10000 });
  // Wait for history to finish loading (spinner disappears)
  await page.waitForSelector('svg.animate-spin', { state: 'hidden', timeout: 10000 }).catch(() => {});
  // Small delay to let React settle
  await page.waitForTimeout(500);
}

export function assertContainsAll(pageContent: string, keywords: string[]): void {
  for (const kw of keywords) {
    expect(pageContent).toContain(kw);
  }
}
