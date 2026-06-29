import os
import logging
from telegram import Update
from telegram.ext import Application, MessageHandler, ContextTypes, filters
import anthropic

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ----------------- CONFIGURAÇÃO (vem das variáveis de ambiente) -----------------
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
GROUP_CHAT_ID = os.environ["GROUP_CHAT_ID"]          # ID do grupo onde o anúncio completo será postado
AUTHORIZED_USER_ID = int(os.environ["AUTHORIZED_USER_ID"])  # Só esse usuário pode acionar o bot

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """Você gera anúncios de produtos para revenda em grupos de Telegram/WhatsApp, em português do Brasil.

Receberá: nome do produto, preço (ou faixa de preço, que indica variação de tamanho/quantidade, NÃO desconto), e um link.

Gere SEMPRE dois formatos, EXATAMENTE nesta estrutura, sem nenhum texto explicativo antes ou depois:

===COMPLETO===
(emoji) NOME DO PRODUTO EM CAIXA ALTA
✅ benefício 1
✅ benefício 2
✅ benefício 3
✅ benefício 4 (opcional)

💰 Por apenas R$XX,XX  (ou "De R$X a R$Y" se houver faixa)
🔗 Link: [LINK]

💡 Dica: uma dica prática de uso do produto.

===CURTO===
Uma versão com no máximo 120 caracteres, só com nome, principal benefício e preço, terminando com [LINK]

Não invente características que não foram informadas. Seja direto e use linguagem de vendas brasileira coloquial."""


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != AUTHORIZED_USER_ID:
        return  # ignora qualquer pessoa que não seja o Jader

    message = update.message
    text = message.text or message.caption
    if not text:
        await message.reply_text("Manda o texto do produto (nome, preço e link).")
        return

    photo_file_id = message.photo[-1].file_id if message.photo else None

    await message.reply_text("Gerando anúncio...")

    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=800,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": text}],
        )
        full_text = response.content[0].text
    except Exception as e:
        logger.exception("Erro ao chamar a API da Claude")
        await message.reply_text(f"Erro ao gerar o anúncio: {e}")
        return

    # Separa os dois formatos
    try:
        completo = full_text.split("===COMPLETO===")[1].split("===CURTO===")[0].strip()
        curto = full_text.split("===CURTO===")[1].strip()
    except IndexError:
        await message.reply_text("Não consegui separar os formatos. Resposta bruta:\n\n" + full_text)
        return

    # Posta o anúncio completo no grupo
    try:
        if photo_file_id:
            await context.bot.send_photo(chat_id=GROUP_CHAT_ID, photo=photo_file_id, caption=completo)
        else:
            await context.bot.send_message(chat_id=GROUP_CHAT_ID, text=completo)
    except Exception as e:
        logger.exception("Erro ao postar no grupo")
        await message.reply_text(f"Gerei o texto, mas falhou ao postar no grupo: {e}")
        return

    # Devolve a versão curta no privado, pra copiar pro WhatsApp
    await message.reply_text(
        f"✅ Anúncio completo postado no grupo!\n\n📏 Versão curta (WhatsApp):\n{curto}"
    )


def main():
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.TEXT | filters.PHOTO, handle_message))
    logger.info("Bot rodando...")
    app.run_polling()


if __name__ == "__main__":
    main()
