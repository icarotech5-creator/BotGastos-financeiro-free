import sqlite3
import re
from datetime import datetime
from telegram.ext import Updater, MessageHandler, Filters, CommandHandler

TOKEN = "8643338320:AAGKSbfMOjRROnMNnm3iNRH90WCl3bmneKM"

# Banco
conn = sqlite3.connect("gastos.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS gastos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item TEXT,
    valor REAL,
    data TEXT
)
""")
conn.commit()

# ---------------- SALVAR ----------------

def salvar_gasto(item, valor):
    data = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("INSERT INTO gastos (item, valor, data) VALUES (?, ?, ?)", (item, valor, data))
    conn.commit()

# ---------------- DELETE ----------------

def deletar(update, context):

    # /delitem (sem argumento) → deleta último
    if not context.args:
        cursor.execute("SELECT id FROM gastos ORDER BY id DESC LIMIT 1")
        resultado = cursor.fetchone()

        if resultado:
            cursor.execute("DELETE FROM gastos WHERE id = ?", (resultado[0],))
            conn.commit()
            update.message.reply_text("Último gasto removido.")
        else:
            update.message.reply_text("Nenhum gasto para remover.")

    # /delitem nome → deleta por nome
    else:
        item = " ".join(context.args)

        cursor.execute("""
            SELECT id FROM gastos
            WHERE item = ?
            ORDER BY id DESC
            LIMIT 1
        """, (item,))

        resultado = cursor.fetchone()

        if resultado:
            # pega os dados antes de deletar
            cursor.execute("SELECT item, valor FROM gastos WHERE id = ?", (resultado[0],))
            item_del, valor_del = cursor.fetchone()

            # deleta
            cursor.execute("DELETE FROM gastos WHERE id = ?", (resultado[0],))
            conn.commit()

            # resposta formatada
            update.message.reply_text(f"Gasto removido: {item_del} - R$ {valor_del:.2f}")
        else:
            update.message.reply_text("Item não encontrado.")

# ---------------- INPUT ----------------

def processar_mensagem(update, context):
    texto = update.message.text

    match = re.match(r"(.+)\s+([\d,.]+)$", texto)
    if match:
        item = match.group(1)
        valor = float(match.group(2).replace(",", "."))
        salvar_gasto(item, valor)
        update.message.reply_text(f"Gasto salvo: {item} - R$ {valor:.2f}")
    else:
        update.message.reply_text("Formato inválido. Use: item valor")

# ---------------- RESUMOS ----------------

def resumo_hoje(update, context):
    hoje = datetime.now().strftime("%Y-%m-%d")
    cursor.execute("SELECT SUM(valor) FROM gastos WHERE data LIKE ?", (f"{hoje}%",))
    total = cursor.fetchone()[0] or 0
    update.message.reply_text(f"Hoje você gastou: R$ {total:.2f}")

def resumo_mes(update, context):
    mes = datetime.now().strftime("%Y-%m")
    cursor.execute("SELECT SUM(valor) FROM gastos WHERE data LIKE ?", (f"{mes}%",))
    total = cursor.fetchone()[0] or 0
    update.message.reply_text(f"No mês você gastou: R$ {total:.2f}")

def top_item(update, context):
    mes = datetime.now().strftime("%Y-%m")

    cursor.execute("""
        SELECT item, SUM(valor)
        FROM gastos
        WHERE data LIKE ?
        GROUP BY item
        ORDER BY SUM(valor) DESC
        LIMIT 1
    """, (f"{mes}%",))

    resultado = cursor.fetchone()

    if resultado:
        update.message.reply_text(f"Maior gasto: {resultado[0]} - R$ {resultado[1]:.2f}")
    else:
        update.message.reply_text("Sem dados.")

# ---------------- LISTA HOJE ----------------

def lista_hoje(update, context):
    hoje = datetime.now().strftime("%Y-%m-%d")

    cursor.execute("""
        SELECT item, valor, data
        FROM gastos
        WHERE data LIKE ?
    """, (f"{hoje}%",))

    resultados = cursor.fetchall()

    if not resultados:
        update.message.reply_text("Nenhum gasto registrado hoje.")
        return

    mensagem = "Gastos de hoje\n\n"
    mensagem += f"{'Item':<15} {'Valor':>7} {'Hora':>6}\n"
    mensagem += "--------------------------------\n"

    total = 0

    for item, valor, data in resultados:
        dt = datetime.fromisoformat(data)
        hora = dt.strftime("%H:%M")

        mensagem += f"{item:<15} R${valor:>6.2f} {hora:>6}\n"
        total += valor

    mensagem += "--------------------------------\n"
    mensagem += f"Total: R${total:.2f}"

    update.message.reply_text(f"```\n{mensagem}\n```", parse_mode="Markdown")

# ---------------- LISTA MES ----------------

def lista_mes(update, context):

    mes = datetime.now().strftime("%Y-%m")

    cursor.execute("""
        SELECT data, item, valor
        FROM gastos
        WHERE data LIKE ?
        ORDER BY data
    """, (f"{mes}%",))

    resultados = cursor.fetchall()

    if not resultados:
        update.message.reply_text("Nenhum gasto registrado este mês.")
        return

    mensagem = "Gastos do mês\n\n"

    dia_atual = None
    total_dia = 0
    total_mes = 0

    for data, item, valor in resultados:

        dt = datetime.fromisoformat(data)
        dia = dt.strftime("%d/%m/%Y")
        hora = dt.strftime("%H:%M")

        if dia != dia_atual:

            if dia_atual is not None:
                mensagem += "--------------------------------\n"
                mensagem += f"Total dia: R${total_dia:.2f}\n\n"

            dia_atual = dia
            total_dia = 0

            mensagem += f"{dia}\n"
            mensagem += f"{'Item':<15} {'Valor':>7} {'Hora':>6}\n"
            mensagem += "--------------------------------\n"

        mensagem += f"{item:<15} R${valor:>6.2f} {hora:>6}\n"

        total_dia += valor
        total_mes += valor

    mensagem += "--------------------------------\n"
    mensagem += f"Total dia: R${total_dia:.2f}\n\n"

    mensagem += "--------------------------------\n"
    mensagem += f"Total mês: R${total_mes:.2f}"

    update.message.reply_text(f"```\n{mensagem}\n```", parse_mode="Markdown")

# ---------------- TOP LISTA ----------------

def toplista(update, context):

    mes = datetime.now().strftime("%Y-%m")

    cursor.execute("""
        SELECT item, valor, data
        FROM gastos
        WHERE data LIKE ?
        ORDER BY valor DESC
    """, (f"{mes}%",))

    resultados = cursor.fetchall()

    if not resultados:
        update.message.reply_text("Nenhum gasto registrado este mês.")
        return

    mensagem = "Ranking de gastos do mês\n\n"
    mensagem += f"{'Item':<15} {'Valor':>7} {'Data':>10}\n"
    mensagem += "------------------------------------------\n"

    total_mes = 0

    for item, valor, data in resultados:
        dt = datetime.fromisoformat(data)
        data_formatada = dt.strftime("%d/%m/%Y")

        mensagem += f"{item:<15} R${valor:>6.2f} {data_formatada:>10}\n"
        total_mes += valor

    mensagem += "------------------------------------------\n"
    mensagem += f"Total mês: R${total_mes:.2f}"

    update.message.reply_text(f"```\n{mensagem}\n```", parse_mode="Markdown")

# ---------------- MAIN ----------------

def main():
    updater = Updater(TOKEN, use_context=True)
    dp = updater.dispatcher

    dp.add_handler(CommandHandler("hoje", resumo_hoje))
    dp.add_handler(CommandHandler("mes", resumo_mes))
    dp.add_handler(CommandHandler("top", top_item))
    dp.add_handler(CommandHandler("listahoje", lista_hoje))
    dp.add_handler(CommandHandler("listames", lista_mes))
    dp.add_handler(CommandHandler("toplista", toplista))

    dp.add_handler(CommandHandler("delitem", deletar))

    dp.add_handler(MessageHandler(Filters.text & ~Filters.command, processar_mensagem))

    updater.start_polling()
    updater.idle()

if __name__ == "__main__":
    main()