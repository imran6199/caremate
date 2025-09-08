# backend/api/endpoints/clients.py
from fastapi import APIRouter, Depends, HTTPException
from typing import List
from backend.models.client import ClientFolder, ClientFolderCreate, ClientDocument
from backend.services.client_service import ClientService

router = APIRouter()

@router.post("/", response_model=ClientFolder)
async def create_client(
    client: ClientFolderCreate,
    service: ClientService = Depends()
):
    """Create new client folder"""
    try:
        return service.create_client_folder(client)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/coordinator/{coordinator_id}", response_model=List[ClientFolder])
async def get_coordinator_clients(
    coordinator_id: int,
    service: ClientService = Depends()
):
    """Get all clients for coordinator"""
    return service.get_coordinator_clients(coordinator_id)

@router.get("/{client_id}", response_model=ClientFolder)
async def get_client(
    client_id: int,
    service: ClientService = Depends()
):
    """Get client by ID"""
    client = service.get_client_by_id(client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    return client

@router.get("/{client_id}/documents", response_model=List[ClientDocument])
async def get_client_documents(
    client_id: int,
    service: ClientService = Depends()
):
    """Get all documents for client"""
    return service.get_client_documents(client_id)

@router.post("/{client_id}/documents")
async def upload_client_document(
    client_id: int,
    document_name: str,
    document_type: str,
    file_path: str,
    service: ClientService = Depends()
):
    """Add document to client folder"""
    try:
        doc_id = service.add_client_document(
            client_id, document_name, document_type, file_path
        )
        return {"document_id": doc_id, "message": "Document uploaded successfully"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))