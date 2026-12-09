"""Select on 2024 and evaluate the exact saved Boston refit on held-out 2025."""
import hashlib
import json
import joblib
import numpy as np
import sklearn
from sklearn.base import clone
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from data_pipeline.boston import (CSV_PATH, DATASET, FEATURES, NUMERIC_FEATURES,
    CATEGORICAL_FEATURES, TARGET, LIMITATIONS, load_boston, building_groups)
from explorer.export import export_model_info

from model.artifacts import ARTIFACT_DIR, MODEL_PATH, METRICS_PATH, REPORT_PATH, SPLIT_PATH

OUTPUT = ARTIFACT_DIR


def make_model(regressor):
    prep = ColumnTransformer([
        ('numeric',StandardScaler(),NUMERIC_FEATURES),
        ('categorical',OneHotEncoder(handle_unknown='ignore',sparse_output=False),CATEGORICAL_FEATURES)])
    return Pipeline([('prep',prep),('reg',TransformedTargetRegressor(
        regressor=regressor,func=np.log1p,inverse_func=np.expm1))])


def evaluate(model, frame):
    y, pred = frame[TARGET],model.predict(frame[FEATURES])
    if not np.isfinite(pred).all() or (pred<=0).any():
        raise ValueError('Candidate produced invalid prices.')
    return {'mae':float(mean_absolute_error(y,pred)), 'rmse':float(np.sqrt(mean_squared_error(y,pred))),
            'r2':float(r2_score(y,pred)), 'n':len(frame)}


def temporal_splits(frame):
    groups = building_groups(frame)
    test = frame[frame.sale_year.eq(2025)]
    test_groups = set(groups.loc[test.index])
    refit = frame[frame.sale_year.lt(2025) & ~groups.isin(test_groups)]
    val = refit[refit.sale_year.eq(2024)]
    val_groups = set(groups.loc[val.index])
    train = refit[refit.sale_year.eq(2023) & ~groups.loc[refit.index].isin(val_groups)]
    if min(len(train),len(val),len(test))<2:
        raise ValueError('Insufficient disjoint temporal/building split rows.')
    return train,val,test,refit


def main():
    frame = load_boston()
    train,val,test,refit = temporal_splits(frame)
    print(f'Boston train-selection={len(train)} validation={len(val)} final-fit={len(refit)} test={len(test)}',flush=True)
    candidates = {'linear_regression':make_model(LinearRegression()),
        'random_forest':make_model(RandomForestRegressor(n_estimators=160,min_samples_leaf=2,
            max_features=.9,random_state=3500,n_jobs=2))}
    results = {}
    for name,candidate in candidates.items():
        candidate.fit(train[FEATURES],train[TARGET])
        results[name] = {'validation':evaluate(candidate,val)}
        print(name,results[name],flush=True)
    best_name = min(results,key=lambda name:results[name]['validation']['mae'])
    model = clone(candidates[best_name]).fit(refit[FEATURES],refit[TARGET])
    test_metrics = evaluate(model,test)
    csv_hash = hashlib.sha256(CSV_PATH.read_bytes()).hexdigest()
    identity = csv_hash+best_name+repr(model.get_params())+sklearn.__version__
    model_id = 'boston-'+hashlib.sha256(identity.encode()).hexdigest()[:16]
    description = ('2023 training and 2024 validation for selection; winner refit on 2023–2024. '
        'All 2025 rows held out. Earlier rows sharing test parcel centroids purged; '
        'validation centroid groups also purged from selection training.')
    metrics = dict(dataset=DATASET,model_id=model_id,best_model=best_name,all_models=results,test=test_metrics,
        features=FEATURES,numeric_features=NUMERIC_FEATURES,categorical_features=CATEGORICAL_FEATURES,
        categories={c:sorted(frame[c].astype(str).unique()) for c in CATEGORICAL_FEATURES},
        price_range=[float(frame[TARGET].min()),float(frame[TARGET].max())],csv_sha256=csv_hash,
        sklearn_version=sklearn.__version__,sample_counts={'train_selection':len(train),'validation':len(val),
            'final_fit':len(refit),'test':len(test),'purged_pre2025_rows':int(frame.sale_year.lt(2025).sum()-len(refit))},
        test_by_property_type={kind:evaluate(model,part) for kind,part in test.groupby('property_type')},
        limits=LIMITATIONS,split_description=description)
    OUTPUT.mkdir(parents=True,exist_ok=True)
    joblib.dump({'model':model,'model_id':model_id,'dataset':DATASET,'features':FEATURES},MODEL_PATH,compress=3)
    report = export_model_info(model,test[FEATURES],test[TARGET],REPORT_PATH,model_id=model_id,
        model_name=f'{best_name.replace("_"," ").title()} · log-price target',
        split_description=description,dataset=DATASET,dataset_notes=LIMITATIONS)
    for field in ['mae','rmse','r2']:
        assert np.isclose(report['metrics'][field],test_metrics[field])
    METRICS_PATH.write_text(json.dumps(metrics,indent=2,allow_nan=False)+'\n')
    split = frame[['property_id','sale_date','sale_year']].copy()
    split['building_group'] = building_groups(frame)
    split['selection_split'] = 'purged'
    split.loc[train.index,'selection_split'] = 'train'
    split.loc[val.index,'selection_split'] = 'validation'
    split.loc[test.index,'selection_split'] = 'test'
    split['in_final_fit'] = split.index.isin(refit.index)
    split.to_csv(SPLIT_PATH,index=False)
    print(f'Saved {model_id}: {test_metrics}',flush=True)


if __name__=='__main__':
    main()
