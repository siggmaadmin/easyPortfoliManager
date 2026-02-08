"""
Financial simulation router – Monte Carlo, retirement, what-if scenarios.

Endpoints
---------
POST /simulation/monte-carlo  – Run Monte Carlo simulation
POST /simulation/retirement   – Retirement calculator
POST /simulation/what-if      – What-if scenario analysis
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.models.database import get_db
from backend.auth import get_current_user
from backend.models.schemas import User
from backend.models.pydantic_schemas import (
    MonteCarloRequest,
    MonteCarloResponse,
    RetirementRequest,
    RetirementResponse,
    WhatIfRequest,
    WhatIfResponse,
)
from backend.services.simulation_service import (
    run_monte_carlo,
    run_retirement_simulation,
    run_what_if_analysis,
)

router = APIRouter(prefix="/simulation", tags=["Simulation"])


# ── POST /simulation/monte-carlo ─────────────────────────────────────
@router.post(
    "/monte-carlo",
    response_model=MonteCarloResponse,
    summary="Run Monte Carlo simulation",
)
async def monte_carlo(
    payload: MonteCarloRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MonteCarloResponse:
    """Run a Monte Carlo simulation projecting portfolio outcomes.

    Parameters include the starting portfolio value, investment horizon
    in years, number of simulation paths, expected return, and
    volatility assumptions.
    """
    if payload.portfolio_value <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Portfolio value must be positive",
        )
    if payload.years < 1 or payload.years > 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Simulation horizon must be between 1 and 50 years",
        )
    try:
        return await run_monte_carlo(
            db=db,
            user_id=current_user.id,
            portfolio_value=payload.portfolio_value,
            years=payload.years,
            num_simulations=payload.num_simulations,
            expected_return=payload.expected_return,
            volatility=payload.volatility,
            annual_contribution=payload.annual_contribution,
            inflation_rate=payload.inflation_rate,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Monte Carlo simulation failed: {exc}",
        )


# ── POST /simulation/retirement ──────────────────────────────────────
@router.post(
    "/retirement",
    response_model=RetirementResponse,
    summary="Retirement calculator",
)
async def retirement(
    payload: RetirementRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RetirementResponse:
    """Project retirement outcomes based on current savings, contributions,
    expected return, withdrawal rate, and life expectancy.
    """
    if payload.current_age >= payload.retirement_age:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Retirement age must be greater than current age",
        )
    if payload.current_savings < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current savings cannot be negative",
        )
    try:
        return await run_retirement_simulation(
            db=db,
            user_id=current_user.id,
            current_age=payload.current_age,
            retirement_age=payload.retirement_age,
            life_expectancy=payload.life_expectancy,
            current_savings=payload.current_savings,
            monthly_contribution=payload.monthly_contribution,
            expected_return=payload.expected_return,
            withdrawal_rate=payload.withdrawal_rate,
            inflation_rate=payload.inflation_rate,
            social_security_monthly=payload.social_security_monthly,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Retirement simulation failed: {exc}",
        )


# ── POST /simulation/what-if ─────────────────────────────────────────
@router.post(
    "/what-if",
    response_model=WhatIfResponse,
    summary="What-if scenario analysis",
)
async def what_if(
    payload: WhatIfRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WhatIfResponse:
    """Evaluate the impact of hypothetical portfolio changes.

    Each scenario specifies a set of trades or allocation changes
    and the simulation returns projected outcomes vs the baseline.
    """
    if not payload.scenarios:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one scenario is required",
        )
    try:
        return await run_what_if_analysis(
            db=db,
            user_id=current_user.id,
            portfolio_id=payload.portfolio_id,
            scenarios=payload.scenarios,
            horizon_months=payload.horizon_months,
        )
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"What-if analysis failed: {exc}",
        )
