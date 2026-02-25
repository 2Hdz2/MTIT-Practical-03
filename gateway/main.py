# gateway/main.py
from fastapi import FastAPI, HTTPException, Request, Depends, status
from fastapi.responses import JSONResponse
import httpx
import logging, time
from typing import Any, Optional
from auth import create_access_token, verify_token, FAKE_USERS
from pydantic import BaseModel

# ── Inline models ─────────────────────────────────────────────────────────
class StudentCreate(BaseModel):
    name: str
    age: int
    email: str
    course: str

class StudentUpdate(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = None
    email: Optional[str] = None
    course: Optional[str] = None

class CourseCreate(BaseModel):
    title: str
    description: str
    credits: int
    instructor: str

class CourseUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    credits: Optional[int] = None
    instructor: Optional[str] = None

class LoginRequest(BaseModel):
    username: str
    password: str

# ── Logging ───────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("gateway")

app = FastAPI(title="API Gateway", version="1.0.0")

SERVICES = {
    "student": "http://localhost:8001",
    "course":  "http://localhost:8002",
}

# ── Middleware ────────────────────────────────────────────────────────────
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    logger.info(f"→ {request.method} {request.url}")
    response = await call_next(request)
    duration = round((time.time() - start) * 1000, 2)
    logger.info(f"← {response.status_code} | {request.method} {request.url.path} | {duration}ms")
    return response

# ── Error handlers ────────────────────────────────────────────────────────
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.error(f"HTTP {exc.status_code} on {request.method} {request.url.path}: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": True,
            "status_code": exc.status_code,
            "detail": exc.detail,
            "path": request.url.path,
            "method": request.method,
        }
        
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "error": True,
            "status_code": 500,
            "detail": "An unexpected internal error occurred.",
            "path": request.url.path,
            "method": request.method,
        }
    )

# ── Forward helper ────────────────────────────────────────────────────────
async def forward_request(service: str, path: str, method: str, **kwargs) -> Any:
    if service not in SERVICES:
        raise HTTPException(status_code=404, detail=f"Service '{service}' not found")

    url = f"{SERVICES[service]}{path}"
    async with httpx.AsyncClient() as client:
        try:
            if method == "GET":
                response = await client.get(url, **kwargs)
            elif method == "POST":
                response = await client.post(url, **kwargs)
            elif method == "PUT":
                response = await client.put(url, **kwargs)
            elif method == "DELETE":
                response = await client.delete(url, **kwargs)
            else:
                raise HTTPException(status_code=405, detail="Method not allowed")

            if response.status_code >= 400:
                try:
                    detail = response.json().get("detail", response.text)
                except Exception:
                    detail = response.text
                raise HTTPException(status_code=response.status_code, detail=detail)

            return JSONResponse(
                content=response.json() if response.text else None,
                status_code=response.status_code
            )
        except httpx.RequestError as e:
            raise HTTPException(status_code=503, detail=f"Service unavailable: {str(e)}")

# ── Auth ──────────────────────────────────────────────────────────────────
@app.post("/auth/login", tags=["Authentication"])
def login(credentials: LoginRequest):
    """Login and receive a JWT token"""
    user = FAKE_USERS.get(credentials.username)
    if not user or user["password"] != credentials.password:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_access_token({"sub": credentials.username, "role": user["role"]})
    return {"access_token": token, "token_type": "bearer"}

# ── Root ──────────────────────────────────────────────────────────────────
@app.get("/")
def read_root():
    return {"message": "API Gateway is running", "services": list(SERVICES.keys())}

# ── Student routes ────────────────────────────────────────────────────────
@app.get("/gateway/students", tags=["Students"])
async def get_all_students(token=Depends(verify_token)):
    return await forward_request("student", "/api/students", "GET")

@app.get("/gateway/students/{student_id}", tags=["Students"])
async def get_student(student_id: int, token=Depends(verify_token)):
    return await forward_request("student", f"/api/students/{student_id}", "GET")

@app.post("/gateway/students", tags=["Students"])
async def create_student(student: StudentCreate, token=Depends(verify_token)):
    return await forward_request("student", "/api/students", "POST", json=student.model_dump())

@app.put("/gateway/students/{student_id}", tags=["Students"])
async def update_student(student_id: int, student: StudentUpdate, token=Depends(verify_token)):
    return await forward_request("student", f"/api/students/{student_id}", "PUT", json=student.model_dump())

@app.delete("/gateway/students/{student_id}", tags=["Students"])
async def delete_student(student_id: int, token=Depends(verify_token)):
    return await forward_request("student", f"/api/students/{student_id}", "DELETE")

# ── Course routes ─────────────────────────────────────────────────────────
@app.get("/gateway/courses", tags=["Courses"])
async def get_all_courses(token=Depends(verify_token)):
    return await forward_request("course", "/api/courses", "GET")

@app.get("/gateway/courses/{course_id}", tags=["Courses"])
async def get_course(course_id: int, token=Depends(verify_token)):
    return await forward_request("course", f"/api/courses/{course_id}", "GET")

@app.post("/gateway/courses", tags=["Courses"])
async def create_course(course: CourseCreate, token=Depends(verify_token)):
    return await forward_request("course", "/api/courses", "POST", json=course.model_dump())

@app.put("/gateway/courses/{course_id}", tags=["Courses"])
async def update_course(course_id: int, course: CourseUpdate, token=Depends(verify_token)):
    return await forward_request("course", f"/api/courses/{course_id}", "PUT", json=course.model_dump())

@app.delete("/gateway/courses/{course_id}", tags=["Courses"])
async def delete_course(course_id: int, token=Depends(verify_token)):
    return await forward_request("course", f"/api/courses/{course_id}", "DELETE")