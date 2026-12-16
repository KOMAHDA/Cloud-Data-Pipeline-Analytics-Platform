"""Идемпотентное наполнение БД для Docker-демонстрации ЛР5."""
import os

from src.api.security import hash_password
from src.api.settings import ROLE_ADMIN
from src.database import SessionLocal
from src.models.algorithm import Algorithm
from src.models.pipeline import Pipeline, PipelineStep
from src.models.user import User


def _get_or_create_admin(db) -> User:
    email = os.getenv("ADMIN_EMAIL", "admin@example.com").lower()
    password = os.getenv("ADMIN_PASSWORD", "admin123")

    user = db.query(User).filter(User.email == email).first()
    if user is None:
        user = User(email=email, hashed_password=hash_password(password), role=ROLE_ADMIN)
        db.add(user)
        db.flush()
        print(f"seed: created admin {email}")
    elif user.role != ROLE_ADMIN:
        user.role = ROLE_ADMIN
        print(f"seed: promoted {email} to ADMIN")
    else:
        print(f"seed: admin {email} already exists")
    return user


def _get_or_create_algorithm(db, code: str, name: str, handler: str) -> Algorithm:
    algorithm = db.query(Algorithm).filter(Algorithm.code == code).first()
    if algorithm is None:
        algorithm = Algorithm(
            code=code,
            name=name,
            description=f"Seed algorithm ({handler})",
            grpc_handler=handler,
            default_params={},
            is_active=True,
        )
        db.add(algorithm)
        db.flush()
        print(f"seed: created algorithm {code}")
    else:
        print(f"seed: algorithm {code} already exists")
    return algorithm


def _get_or_create_demo_pipeline(db, admin_id: int, clean: Algorithm, normalize: Algorithm) -> Pipeline:
    title = "Demo pipeline"
    pipeline = db.query(Pipeline).filter(Pipeline.title == title).first()
    if pipeline is not None:
        print(f"seed: pipeline '{title}' already exists")
        return pipeline

    pipeline = Pipeline(
        title=title,
        description="Seed pipeline: clean nulls and normalize",
        created_by=admin_id,
        is_published=True,
    )
    db.add(pipeline)
    db.flush()
    db.add(
        PipelineStep(
            pipeline_id=pipeline.id,
            algorithm_id=clean.id,
            step_order=1,
            step_params={"drop_ratio": 0.1},
        )
    )
    db.add(
        PipelineStep(
            pipeline_id=pipeline.id,
            algorithm_id=normalize.id,
            step_order=2,
            step_params={"method": "min-max"},
        )
    )
    print(f"seed: created pipeline '{title}'")
    return pipeline


def main() -> None:
    with SessionLocal() as db:
        admin = _get_or_create_admin(db)
        clean = _get_or_create_algorithm(db, "alg_clean", "Очистка данных", "clean_nulls")
        normalize = _get_or_create_algorithm(db, "alg_ml", "Нормализация данных", "normalize")
        _get_or_create_demo_pipeline(db, admin.id, clean, normalize)
        db.commit()
        print("seed: done")


if __name__ == "__main__":
    main()
