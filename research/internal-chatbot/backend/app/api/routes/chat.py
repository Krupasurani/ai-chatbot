from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from app.models.schemas import ChatRequest, ChatResponse, IntentRequest, IntentResponse
from app.services.chatbot_service import chatbot_service
from app.utils.logger import setup_logger
from datetime import datetime
import json

router = APIRouter()
logger = setup_logger(__name__)


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Send a message and get a response from the intelligent chatbot.

    The chatbot handles:
    - Template search and recommendations
    - Field collection for project creation
    - Project creation via DevCenter API
    - Project status tracking
    - General queries with conversation memory

    Args:
        request: Chat request with message, optional conversation ID, and user email

    Returns:
        Chat response with assistant message, context, and suggestions
    """
    try:
        logger.info(f"Received chat request: {request.message[:50]}... (conv_id: {request.conversation_id})")

        # Process message through chatbot service
        response = await chatbot_service.process_message(
            message=request.message,
            conversation_id=request.conversation_id,
            user_email=request.user_email
        )

        logger.info(f"Response generated with intent: {response.intent}")
        return response

    except Exception as e:
        logger.error(f"Error processing chat request: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing request: {str(e)}")


@router.post("/intent", response_model=IntentResponse)
async def detect_intent(request: IntentRequest):
    """
    Detect the intent of a user message.
    
    Args:
        request: Intent request with message
        
    Returns:
        Detected intent and confidence
    """
    try:
        logger.info(f"Detecting intent for: {request.message[:50]}...")
        
        llm = get_llm_service()
        result = await llm.detect_intent(request.message)
        
        return IntentResponse(
            intent=result.get("intent", "unknown"),
            confidence=result.get("confidence", 0.0),
            entities=result.get("entities")
        )
        
    except Exception as e:
        logger.error(f"Error detecting intent: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error detecting intent: {str(e)}")


@router.post("/templates", response_model=ChatResponse)
async def query_templates(request: ChatRequest):
    """
    Get information about available project templates.
    
    Args:
        request: Chat request with template-related query
        
    Returns:
        Template information response
    """
    try:
        logger.info(f"Template query received: {request.message[:50]}...")
        
        conversation_id = request.conversation_id or generate_conversation_id()
        template_svc = get_template_service()
        
        # Process template query
        response_text = template_svc.handle_template_query(request.message)
        
        sources = [
            {
                "content": "Template information from internal knowledge base",
                "metadata": {"type": "template_catalog", "source": "templates.json"}
            }
        ]
        
        response = ChatResponse(
            message=response_text,
            conversation_id=conversation_id,
            sources=sources,
            intent="query_templates",
            confidence=1.0,
            timestamp=datetime.now().isoformat()
        )
        
        return response
        
    except Exception as e:
        logger.error(f"Error processing template query: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing template query: {str(e)}")


@router.websocket("/chat/stream")
async def chat_stream(websocket: WebSocket):
    """
    WebSocket endpoint for streaming chat responses.
    
    Args:
        websocket: WebSocket connection
    """
    await websocket.accept()
    logger.info("WebSocket connection established")
    
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message_data = json.loads(data)
            message = message_data.get("message", "")
            use_rag = message_data.get("use_rag", True)
            
            logger.info(f"Received WebSocket message: {message[:50]}...")
            
            # Get services
            rag = get_rag_system()
            llm = get_llm_service()
            
            # Retrieve context if RAG enabled
            context = ""
            if use_rag:
                retrieved_docs = rag.retrieve(message)
                context = "\n\n".join([doc.page_content for doc in retrieved_docs])
            
            # Stream response
            async for chunk in llm.stream_response(message, context):
                await websocket.send_text(json.dumps({"chunk": chunk}))
            
            # Send completion signal
            await websocket.send_text(json.dumps({"done": True}))
            
    except WebSocketDisconnect:
        logger.info("WebSocket connection closed")
    except Exception as e:
        logger.error(f"WebSocket error: {str(e)}")
        await websocket.close()
