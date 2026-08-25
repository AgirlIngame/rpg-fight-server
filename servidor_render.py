import asyncio
import os
import json
import random
import string
import websockets


salas = {}


def gerar_codigo():
    return "".join(
        random.choices(
            string.ascii_uppercase + string.digits,
            k=5
        )
    )


async def enviar(ws, tipo, dados=None):
    mensagem = {
        "tipo": tipo,
        "dados": dados
    }

    await ws.send(
        json.dumps(
            mensagem,
            ensure_ascii=False
        )
    )


async def criar_sala(ws, dados=None):

    codigo = gerar_codigo()

    while codigo in salas:
        codigo = gerar_codigo()

    salas[codigo] = {
        "jogadores": [ws],
        "dados_jogadores": {},
        "movimentos_usados": set(),
        "turno": 0
    }

    dados = dados or {}
    salas[codigo]["dados_jogadores"][ws] = {
        "nome": dados.get("nome", "Player 1"),
        "feminino": bool(dados.get("feminino", False)),
    }

    await enviar(
        ws,
        "sala_criada",
        {
            "codigo": codigo
        }
    )

    print(
        f"Sala {codigo} criada."
    )

    return codigo


async def entrar_sala(ws, codigo, dados=None):

    codigo = codigo.upper()

    if codigo not in salas:

        await enviar(
            ws,
            "erro",
            {
                "mensagem":
                "Sala não encontrada."
            }
        )

        return None


    sala = salas[codigo]


    if len(
        sala["jogadores"]
    ) >= 2:

        await enviar(
            ws,
            "erro",
            {
                "mensagem":
                "Sala cheia."
            }
        )

        return None


    sala["jogadores"].append(
        ws
    )

    dados = dados or {}
    sala["dados_jogadores"][ws] = {
        "nome": dados.get("nome", "Player 2"),
        "feminino": bool(dados.get("feminino", False)),
    }


    await enviar(
        ws,
        "entrou",
        {
            "codigo": codigo
        }
    )


    for indice, jogador in enumerate(sala["jogadores"]):
        outro = sala["jogadores"][1 - indice]
        dados_outro = sala["dados_jogadores"].get(outro, {})
        await enviar(
            jogador,
            "partida_pronta",
            {
                "codigo": codigo,
                "indice": indice,
                "oponente": dados_outro.get("nome", "Oponente"),
                "oponente_feminino": dados_outro.get("feminino", False)
            }
        )


    print(
        f"Segundo jogador entrou em {codigo}"
    )

    return codigo


async def transmitir(
    sala,
    remetente,
    mensagem
):

    for jogador in sala["jogadores"]:

        if jogador != remetente:

            try:

                await jogador.send(
                    mensagem
                )

            except:
                pass


async def processar_movimento(
    ws,
    sala,
    dados
):

    nome = (
        dados
        .get("movimento", "")
        .strip()
        .lower()
    )


    if not nome:

        await enviar(
            ws,
            "erro",
            {
                "mensagem":
                "Movimento inválido."
            }
        )

        return


    # ======================================
    # REGRA GLOBAL
    # NINGUÉM REPETE MOVIMENTO
    # ======================================

    if nome in sala[
        "movimentos_usados"
    ]:

        await enviar(
            ws,
            "movimento_repetido",
            {
                "movimento": nome
            }
        )

        return


    sala[
        "movimentos_usados"
    ].add(nome)


    await enviar(
        ws,
        "movimento_aceito",
        {
            "movimento": nome
        }
    )


    mensagem = json.dumps(
        {
            "tipo":
            "movimento_oponente",

            "dados":
            dados
        },

        ensure_ascii=False
    )


    await transmitir(
        sala,
        ws,
        mensagem
    )


async def cliente(ws):

    codigo_sala = None

    try:

        async for mensagem in ws:

            dados = json.loads(
                mensagem
            )

            tipo = dados.get(
                "tipo"
            )

            conteudo = dados.get(
                "dados",
                {}
            )


            # ==============================
            # CRIAR SALA
            # ==============================

            if tipo == "criar_sala":

                codigo_sala = (
                    await criar_sala(
                        ws,
                        conteudo
                    )
                )


            # ==============================
            # ENTRAR
            # ==============================

            elif tipo == "entrar_sala":

                codigo = conteudo.get(
                    "codigo",
                    ""
                )

                codigo_sala = (
                    await entrar_sala(
                        ws,
                        codigo,
                        conteudo
                    )
                )


            # ==============================
            # MOVIMENTO
            # ==============================

            elif tipo == "movimento":

                if (
                    codigo_sala
                    not in salas
                ):

                    continue


                await processar_movimento(

                    ws,

                    salas[
                        codigo_sala
                    ],

                    conteudo
                )


    except websockets.ConnectionClosed as erro:
        print(f"Cliente desconectado | código={getattr(erro, 'code', 'desconhecido')} | motivo={getattr(erro, 'reason', '') or 'sem motivo'}")


    finally:

        if (
            codigo_sala
            and
            codigo_sala in salas
        ):

            sala = salas[
                codigo_sala
            ]


            if ws in sala[
                "jogadores"
            ]:

                sala[
                    "jogadores"
                ].remove(ws)
                sala.get("dados_jogadores", {}).pop(ws, None)


            if not sala[
                "jogadores"
            ]:

                del salas[
                    codigo_sala
                ]


async def main():

    print(
        "=============================="
    )

    print(
        " RPG FIGHT - SERVIDOR ONLINE"
    )

    print(
        "=============================="
    )

    print(
        "\nServidor iniciado."
    )


    porta = int(os.environ.get("PORT", "8765"))

    print(f"Porta: {porta}")

    async with websockets.serve(
        cliente,
        "0.0.0.0",
        porta,
        ping_interval=20,
        ping_timeout=60,
        close_timeout=10
    ):

        await asyncio.Future()


if __name__ == "__main__":

    asyncio.run(
        main()
    )