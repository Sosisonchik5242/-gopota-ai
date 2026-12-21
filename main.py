import os
import logging
from collections import defaultdict, deque

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message
from openai import AsyncOpenAI

logging.basicConfig(level=logging.INFO)

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

bot = Bot(token=TELEGRAM_BOT_TOKEN)
dp = Dispatcher()
ai = AsyncOpenAI(api_key=OPENAI_API_KEY)

# Короткая история хранится в памяти процесса и сбрасывается при перезапуске.
histories = defaultdict(lambda: deque(maxlen=12))
SYSTEM_PROMPT = (
    "Ты Gopota — дружелюбный ИИ-помощник в Telegram. "
    "Отвечай ясно, полезно и на языке пользователя. "
    "Если не знаешь ответа, честно скажи об этом."
)

@dp.message(CommandStart())
async def start(message: Message):
    histories[message.from_user.id].clear()
    await message.answer(
        "Привет! Я Gopota AI 🤖\n"
        "Задай мне вопрос — постараюсь помочь.\n\n"
        "Команда /reset очищает контекст нашего разговора."
    )

@dp.message(Command("reset"))
async def reset(message: Message):
    histories[message.from_user.id].clear()
    await message.answer("Контекст разговора очищен. Начнём заново!")

@dp.message(F.text)
async def chat(message: Message):
    user_id = message.from_user.id
    history = histories[user_id]
    history.append({"role": "user", "content": message.text})

    try:
        response = await ai.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, *list(history)],
            max_tokens=700,
        )
        answer = response.choices[0].message.content or "Не получилось сформировать ответ."
        history.append({"role": "assistant", "content": answer})
        # Telegram ограничивает длину одного сообщения.
        for start in range(0, len(answer), 4000):
            await message.answer(answer[start:start + 4000])
    except Exception:
        logging.exception("AI request failed")
        # Убираем последнее сообщение, чтобы история не содержала неотвеченный запрос.
        if history and history[-1].get("role") == "user":
            history.pop()
        await message.answer(
            "Не удалось получить ответ от ИИ. Попробуй ещё раз чуть позже."
        )

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
