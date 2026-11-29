from fastapi import APIRouter, HTTPException, Query
from src.auth import get_current_user
from fastapi import Depends
from src.services.tournament_service import TournamentService
from src.models.tournament import VideoCreate, VideoUpdate, TournamentCreate, MatchupResult, TournamentFinalResult, YouTubeSearchRequest
from src.services.youtube_search_service import YouTubeSearchUnavailable

# Cria o roteador para este módulo
router = APIRouter(tags=["Torneios"])

# Inicializa o Service
service = TournamentService()

@router.post("/torneios", status_code=201)
def criar_torneio(dados: TournamentCreate, usuario: dict = Depends(get_current_user)):
    try:
        novo_torneio = service.create_new_tournament(
            titulo=dados.titulo,
            owner_uid=usuario['uid'],
        )
        return {"mensagem": "Torneio criado com sucesso!", "id": novo_torneio.id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/videos/buscar")
def buscar_musicas(dados: YouTubeSearchRequest, usuario: dict = Depends(get_current_user)):
    try:
        candidatos = service.search_music_candidates(
            dados.musica.strip(),
            dados.artista.strip(),
            dados.torneio_id,
        )
        return {'items': candidatos}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except YouTubeSearchUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

@router.get("/torneios")
def listar_torneios():
    return service.get_all_tournaments()

@router.delete("/torneios/{torneio_id}", status_code=204)
def excluir_torneio(torneio_id: str, usuario: dict = Depends(get_current_user)):
    try:
        service.delete_tournament(torneio_id, usuario['uid'])
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/torneios/{torneio_id}")
def detalhes_torneio(
    torneio_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    try:
        torneio = service.tournament_repo.get_tournament(torneio_id)
        if not torneio:
            raise ValueError("Torneio não encontrado.")
        return {
            "torneio": torneio,
            "ranking": service.get_tournament_ranking(torneio_id, page, page_size),
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/torneios/{torneio_id}/videos")
def listar_videos_do_torneio(torneio_id: str):
    try:
        return service.get_tournament_videos(torneio_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/torneios/{torneio_id}/videos", status_code=201)
def adicionar_video_ao_torneio(torneio_id: str, dados: VideoCreate, usuario: dict = Depends(get_current_user)):
    try:
        return service.add_video_to_tournament(torneio_id, usuario['uid'], dados.url_youtube)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        status_code = 404 if str(e) == "Torneio não encontrado." else 409
        raise HTTPException(status_code=status_code, detail=str(e))

@router.put("/torneios/{torneio_id}/videos/{video_id}")
def atualizar_video_do_torneio(
    torneio_id: str,
    video_id: str,
    dados: VideoUpdate,
    usuario: dict = Depends(get_current_user),
):
    try:
        return service.update_tournament_video(torneio_id, usuario['uid'], video_id, dados.url_youtube)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        status_code = 404 if str(e) in {"Torneio não encontrado.", "Música não encontrada neste torneio."} else 409
        raise HTTPException(status_code=status_code, detail=str(e))

@router.delete("/torneios/{torneio_id}/videos/{video_id}", status_code=204)
def remover_video_do_torneio(
    torneio_id: str,
    video_id: str,
    usuario: dict = Depends(get_current_user),
):
    try:
        service.delete_tournament_video(torneio_id, usuario['uid'], video_id)
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        status_code = 404 if str(e) in {"Torneio não encontrado.", "Música não encontrada neste torneio."} else 409
        raise HTTPException(status_code=status_code, detail=str(e))

@router.get("/torneios/{torneio_id}/jogar")
def iniciar_partida(torneio_id: str, tamanho: str = Query("max")):
    try:
        return service.start_tournament(torneio_id, tamanho)
    except ValueError as e:
        status_code = 404 if str(e) == "Torneio não encontrado." else 400
        raise HTTPException(status_code=status_code, detail=str(e))

@router.post("/duelos/resultado")
def registrar_duelo(resultado: MatchupResult):
    try:
        resposta = service.register_match_winner(
            tournament_id=resultado.torneio_id,
            vencedor_id=resultado.vencedor_id, 
            perdedor_id=resultado.perdedor_id
        )
        return resposta
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/torneios/resultado")
def salvar_resultado_torneio(resultado: TournamentFinalResult):
    try:
        service.save_tournament_result(
            tournament_id=resultado.torneio_id,
            champion_id=resultado.campeao_id,
            statistics=resultado.estatisticas,
        )
        return {"mensagem": "Resultado do torneio salvo."}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
