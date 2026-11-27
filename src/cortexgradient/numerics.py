"""Numerical translation of the BrainSpace MATLAB pipeline (commit 31eafd3) with explicit checks.

pearson_z  Pearson FC between vertex time series, Fisher z, zero diagonal
affinity   keep the top 10% of each row, cosine similarity of the sparse rows, negative values set to 0
diffusion  diffusion map (alpha = 0.5): eigenvectors of the symmetric normalized kernel, k = floor(sqrt(n))
           eigenpairs by Lanczos (fixed start vector), embedding = (psi_i / psi_0) * mu_i / (1 - mu_i)
align      generalized Procrustes alignment without scaling, 10 iterations, starting from a reference
parity     numerical self-test against a dense eigendecomposition and scipy's cosine distance
"""
import numpy as np
from scipy.linalg import eig, svd
from scipy.sparse.linalg import eigsh

def pearson_z(x):
    x=np.asarray(x,np.float64);assert np.isfinite(x).all()
    x=x-x.mean(axis=0);norm=np.linalg.norm(x,axis=0);assert (norm>0).all()
    x/=norm;fc=x.T@x;np.clip(fc,-1+1e-7,1-1e-7,out=fc);np.arctanh(fc,out=fc);np.fill_diagonal(fc,0)
    assert np.isfinite(fc).all();return fc

def affinity(z):
    a=z.copy();threshold=np.quantile(a,.9,axis=1,method='hazen');a[a<threshold[:,None]]=0
    retained=np.count_nonzero(a,axis=1);norm=np.linalg.norm(a,axis=1);assert (norm>0).all(),'Empty sparse FC row'
    a/=norm[:,None];K=a@a.T;np.maximum(K,0,out=K);np.fill_diagonal(K,1)
    symmetry=float(np.max(abs(K-K.T)));assert symmetry<=1e-10
    reached=np.zeros(len(K),bool);todo=[0];reached[0]=True
    while todo and not reached.all():
        i=todo.pop();new=(K[i]>0)&~reached;todo.extend(np.flatnonzero(new).tolist());reached|=new
    assert reached.all(),'Disconnected affinity graph'
    return K,dict(symmetry_max_abs=symmetry,connected=True,retained_min=int(retained.min()),retained_max=int(retained.max()),threshold_min=float(threshold.min()),threshold_max=float(threshold.max()),negative_retained=int((a<0).sum()))

def diffusion(K,random_seed=20261102,n_components=10,dense=False):
    n=len(K);d=K.sum(axis=1)**(-.5);L=K*d[:,None]*d[None,:];degree=L.sum(axis=1);scale=degree**(-.5)
    S=L*scale[:,None]*scale[None,:];k=max(2,int(np.floor(np.sqrt(n))))
    if dense:
        from scipy.linalg import eigh
        w,q=eigh(S);w,q=w[-k:][::-1],q[:,-k:][:,::-1]
    else:
        w,q=eigsh(S,k=k,which='LA',tol=1e-9,maxiter=10000,v0=np.random.default_rng(random_seed).normal(size=n));idx=np.argsort(w)[::-1];w,q=w[idx],q[:,idx]
    residual=float(np.max(np.linalg.norm(S@q-q*w,axis=0)));assert residual<=1e-7
    assert abs(w[0]-1)<1e-8 and np.all(w[1:n_components+1]>0) and w[1]<1
    v=q*scale[:,None];v/=np.linalg.norm(v,axis=0);v*=np.where(v[np.argmax(abs(v),axis=0),np.arange(k)]<0,-1,1)
    psi=v/v[:,[0]];weights=w[1:]/(1-w[1:]);embedding=psi[:,1:n_components+1]*weights[:n_components]
    return dict(embedding=embedding,eigenvalues=w,diffusion_weights=weights,right_eigenvectors=v,eigenspectrum_count=k,returned_embedding_components=n_components,residual=residual)

def align(raw,reference,iterations=10):
    target=reference.copy();trace=[]
    for it in range(iterations):
        aligned=[];rot=[]
        for x in raw:
            u,_,vt=svd(x.T@target,full_matrices=False);R=u@vt;y=x@R
            assert np.max(abs(R.T@R-np.eye(len(R))))<=1e-10
            assert abs(np.linalg.norm(y)/np.linalg.norm(x)-1)<=1e-10
            aligned.append(y);rot.append(R)
        mean=np.mean(aligned,axis=0);trace.append(float(np.linalg.norm(mean-target)))
        if it<iterations-1:target=mean
    return np.array(aligned),np.array(rot),mean,target,trace

def parity():
    rng=np.random.default_rng(20261102);x=rng.normal(size=(250,160));x+=rng.normal(size=(250,5))@rng.normal(size=(5,160))
    z=pearson_z(x);K,qc=affinity(z);ours=diffusion(K,dense=True)
    d=K.sum(axis=1)**(-.5);L=K*d[:,None]*d[None,:];M=L/L.sum(axis=1)[:,None];w,v=eig(M);assert np.max(abs(w.imag))<1e-10
    ix=np.argsort(w.real)[::-1][:ours['eigenspectrum_count']];w=w.real[ix];v=v.real[:,ix];v/=np.linalg.norm(v,axis=0);v*=np.where(v[np.argmax(abs(v),axis=0),np.arange(len(w))]<0,-1,1)
    e=(v/v[:,[0]])[:,1:11]*(w[1:11]/(1-w[1:11]));error=float(np.max(abs(e-ours['embedding'])));assert error<1e-6
    iterative=diffusion(K);err2=float(np.max(abs(iterative['embedding']-ours['embedding'])));assert err2<1e-6
    from scipy.spatial.distance import pdist,squareform
    sp=z.copy();sp[sp<np.quantile(sp,.9,axis=1,method='hazen')[:,None]]=0
    expected=np.maximum(1-squareform(pdist(sp,'cosine')),0);kernel_err=float(np.max(abs(K-expected)));assert kernel_err<1e-10
    R=np.linalg.qr(rng.normal(size=(10,10)))[0];a,rot,_,_,_=align([e@R],e,1);assert np.max(abs(a[0]-e))<1e-10
    return dict(dense_M_vs_symmetric_max_abs=error,eigsh_vs_dense_max_abs=err2,cosine_vs_pdist=kernel_err,scale_recovery_error=float(abs(np.linalg.norm(a[0])/np.linalg.norm(e)-1)),passed=True)
