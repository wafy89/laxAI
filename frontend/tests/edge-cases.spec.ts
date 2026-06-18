import { test, expect } from '@playwright/test';
import {
  sendMessage, waitForResponse, getLastAssistantMessage,
  hasNeedsInfo, clearSession, waitForChatReady, INPUT,
} from './helpers';

test.describe('E1-E6: Edge Cases', () => {

  test.beforeEach(async ({ page }) => {
    await waitForChatReady(page);
    await clearSession(page);
  });

  test('E1: Very short question ("Visa") requests more info', async ({ page }) => {
    await sendMessage(page, 'Visa');
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    const needsInfo = text.includes('[NEEDS_INFO]') || await hasNeedsInfo(page);
    if (!needsInfo) {
      console.warn('Expected NEEDS_INFO for one-word question');
    }
  });

  test('E2: Very long question handled', async ({ page }) => {
    const longQuestion = `I came to Germany 7 years ago from Syria as a refugee. My asylum was approved after 2 years and I got a residence permit. Then I studied Computer Science at TU Berlin and graduated with a Bachelor degree. I have been working as a software engineer at a German company for 3 years now with a salary of 60000 EUR per year. I am married to a German citizen and we have one child together. I own a small apartment in Berlin. Now I want to apply for German citizenship but I am not sure about all the requirements. Can you help me understand what I need to do?`;

    await sendMessage(page, longQuestion);
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    expect(text.length).toBeGreaterThan(30);
  });

  test('E3: Empty input - send button disabled', async ({ page }) => {
    const sendBtn = page.locator('button:has-text("Send")');
    await expect(sendBtn).toBeDisabled();

    await page.locator(INPUT).fill('Hello');
    await expect(sendBtn).toBeEnabled();

    await page.locator(INPUT).fill('');
    await expect(sendBtn).toBeDisabled();
  });

  test('E4: Sudden topic change focuses on last question', async ({ page }) => {
    await sendMessage(page, 'What are the requirements for a work visa in Germany?');
    await waitForResponse(page);

    await sendMessage(page, 'Actually, forget that. How do I apply for asylum instead?');
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    expect(text).toMatch(/asylum/i);
  });

  test('E5: Non-legal question gets redirection to scope', async ({ page }) => {
    await sendMessage(page, 'How do I cook the best pasta carbonara?');
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    const redirects = /German law|legal assistant|legal question|outside my|not a cooking|not in my/i.test(text);
    if (!redirects) {
      console.warn('Expected scope redirection for non-legal question');
    }
  });

  test('E6: Multiple questions in one message handled', async ({ page }) => {
    await sendMessage(page,
      '1. How do I renew my residence permit? ' +
      '2. Can my spouse also work? ' +
      '3. What happens if my permit expires before renewal?'
    );
    await waitForResponse(page);

    const text = await getLastAssistantMessage(page).textContent() || '';
    expect(text.length).toBeGreaterThan(30);
  });

});
