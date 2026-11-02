"""Convex quadratic subproblem with an independent LP optimality-gap check.

For convex f, f(x)-f* <= grad(f)(x) @ (x-y), where y minimizes the
linearized objective over the same polytope. A solver success flag alone is
not an optimality certificate. SQP is attempted first, as in the paper;
OSQP is a declared numerical fallback for the same quadratic subproblem.
"""
import numpy as np
from scipy.optimize import minimize,linprog,LinearConstraint
from scipy.sparse import csc_matrix,eye,vstack
import osqp
import time
from types import SimpleNamespace


def solve_quadratic(H,c,A,lo,hi,bounds,start,mode='hybrid',constant=0.):
    if mode not in ('hybrid','slsqp','osqp'):raise ValueError('Unknown quadratic solver')
    fixed=np.abs(hi-lo)<1e-12
    options=dict(A_ub=np.vstack([A[~fixed],-A[~fixed]]),b_ub=np.r_[hi[~fixed],-lo[~fixed]],
                 A_eq=A[fixed] if fixed.any() else None,b_eq=lo[fixed] if fixed.any() else None,
                 bounds=bounds,method='highs',options={'primal_feasibility_tolerance':1e-10,'dual_feasibility_tolerance':1e-10})
    objective=lambda x:float(x@H@x+2*c@x+constant)
    gradient=lambda x:2*(H@x+c)
    scale=max(1.,float(np.max(np.abs(H)))/1000.)
    constraints=[LinearConstraint(A[mask],lo[mask],hi[mask]) for mask in (fixed,~fixed) if mask.any()]
    started=time.perf_counter()
    if mode=='osqp':result=SimpleNamespace(x=start,success=False,status=None,message='SQP not requested')
    else:
        result=minimize(lambda x:objective(x)/scale,start,jac=lambda x:gradient(x)/scale,
            method='SLSQP',bounds=bounds,constraints=constraints,options={'maxiter':1000,'ftol':1e-11})
    sqp={'success':bool(result.success),'status':result.status,'message':str(result.message),
         'elapsed_ms':(time.perf_counter()-started)*1000 if mode!='osqp' else None,
         'quadratic_value':objective(result.x) if mode!='osqp' else None}

    def certificate(x):
        if x is None or not np.isfinite(x).all():return None
        lower=np.array([b[0] for b in bounds]);upper=np.array([b[1] for b in bounds])
        residual=max(0.,float(np.max(lo-A@x)),float(np.max(A@x-hi)),
                     float(np.max(lower-x)),float(np.max(x-upper)))
        input_residual=max(0.,float(np.max(lower-x)),float(np.max(x-upper)))
        if residual>1e-8 or input_residual>5e-11:
            return {'certified':False,'primal_residual':residual,'input_residual':input_residual}
        g=gradient(x);oracle=linprog(g,**options)
        if not oracle.success:return None
        # A feasible primal oracle is not a lower bound. Construct a valid
        # Lagrangian dual bound over the finite control box, even when the LP
        # dual has a small stationarity residual. This avoids overclaiming
        # optimality from an approximately solved linearization.
        dual=np.minimum(oracle.ineqlin.marginals,0.)
        reduced=g-options['A_ub'].T@dual
        dual_bound=float(options['b_ub']@dual)
        if fixed.any():
            equality=oracle.eqlin.marginals
            reduced-=options['A_eq'].T@equality
            dual_bound+=float(options['b_eq']@equality)
        dual_bound+=float(reduced@np.where(reduced>=0,lower,upper))
        gap=max(0.,float(g@x-dual_bound))
        tolerance=1e-6*max(1.,abs(objective(x)))
        return {'primal_residual':residual,'optimality_gap_upper_bound':gap,
                'linearized_dual_lower_bound':dual_bound,
                'optimality_gap_tolerance':tolerance,'certified':gap<=tolerance}

    check=certificate(result.x) if mode!='osqp' else None
    sqp['certificate']=check
    if check and check['certified']:
        return result.x,dict(check,solver='SLSQP',termination=str(result.message),sqp=sqp)
    if mode=='slsqp':return None,{'certified':False,'solver':'SLSQP','termination':str(result.message),'sqp':sqp,'certificate':check}
    solver=osqp.OSQP()
    matrix=vstack([csc_matrix(A),eye(len(c),format='csc')],format='csc')
    row_scale=np.maximum(np.asarray(abs(matrix).max(axis=1).toarray()).ravel(),1e-12)
    matrix=matrix.multiply((1/row_scale)[:,None]).tocsc()
    solver.setup(P=csc_matrix(2*H/scale),q=2*c/scale,A=matrix,
        l=np.r_[lo,[b[0] for b in bounds]]/row_scale,u=np.r_[hi,[b[1] for b in bounds]]/row_scale,
        verbose=False,eps_abs=1e-11,eps_rel=1e-11,max_iter=200000,
        polishing=True,polish_refine_iter=10,delta=1e-9,adaptive_rho_interval=50)
    solver.warm_start(x=result.x if np.isfinite(result.x).all() else start)
    started=time.perf_counter();fallback=solver.solve(raise_error=False)
    qp={'status':str(fallback.info.status),'elapsed_ms':(time.perf_counter()-started)*1000,
        'quadratic_value':objective(fallback.x) if fallback.info.status_val in (1,2) else None}
    check=certificate(fallback.x) if fallback.info.status_val in (1,2) else None
    candidate=fallback.x
    # A numerical QP solution can lie a few ulps outside an active input bound.
    # Recover a feasible point by an explicit nearest-polytope LP, never by
    # clipping controls or loosening the model's validators. Re-certify the
    # original quadratic objective after recovery.
    if candidate is not None and np.isfinite(candidate).all() and (not check or not check['certified']):
        n=len(c);identity=np.eye(n)
        recovery=linprog(np.r_[np.zeros(n),np.ones(n)],
            A_ub=np.vstack([np.c_[A,np.zeros_like(A)],np.c_[-A,np.zeros_like(A)],
                            np.c_[identity,-identity],np.c_[-identity,-identity]]),
            b_ub=np.r_[hi,-lo,candidate,-candidate],bounds=bounds+[(0,None)]*n,
            method='highs',options={'primal_feasibility_tolerance':1e-10,'dual_feasibility_tolerance':1e-10})
        if recovery.success:
            candidate=recovery.x[:n];check=certificate(candidate)
            qp['feasibility_recovery_l1']=float(recovery.fun)
    if check and check['certified']:
        return candidate,dict(check,solver='OSQP fallback' if mode=='hybrid' else 'OSQP',termination=str(fallback.info.status),
                               sqp_termination=str(result.message),sqp=sqp,qp=qp)
    return None,{'certified':False,'solver':'SLSQP + OSQP',
                 'termination':f'{result.message}; {fallback.info.status}',
                 'certificate':check,'sqp':sqp,'qp':qp}
