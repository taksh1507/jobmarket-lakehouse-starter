"""Web contracts: reconciliation, security, filtering and monitoring isolation."""
import sqlite3
import json
from datetime import date
import numpy as np
import pytest
from api.services.analytics_service import clean_row_dict
from api.services.dashboard_service import web_demo_bundle, build_dashboard, select_bundle


def test_array_fields_serialize_without_ambiguous_truth():
    assert clean_row_dict({'list': ['a', 'b'], 'array': np.array(['a', 'b']), 'missing': np.nan}) == {'list': ['a', 'b'], 'array': ['a', 'b'], 'missing': None}


def test_web_demo_marginals_reconcile():
    result = build_dashboard(web_demo_bundle(), None, None, 'USD')
    total = result['overview'].total_postings
    for key, field in [('companies','total_postings'),('all_trends','total_postings'),('workplaces','job_count'),('locations','job_count'),('seniority','job_count'),('distribution','total_postings')]:
        assert sum(getattr(r, field) for r in result[key]) == total
    assert sum(r.remote_postings_count for r in result['all_trends']) == sum(r.job_count for r in result['workplaces'] if r.workplace_type == 'REMOTE')
    assert result['validation']['is_valid']


def test_dashboard_http_typed_contract(client):
    response = client.get('/api/v1/dashboard?mode=demo&currency=EUR')
    assert response.status_code == 200
    body = response.json()
    assert body['data_mode'] == 'demo'
    assert {r['currency'] for r in body['salaries']} == {'EUR'}
    assert body['validation']['records_validated'] is None
    assert 'errors' not in next(iter(body['validation']['datasets'].values()))


def test_dashboard_dates_only_filter_hiring(client):
    full = client.get('/api/v1/dashboard?mode=demo').json()
    filtered = client.get('/api/v1/dashboard?mode=demo&start_date=2026-10-10&end_date=2026-10-12').json()
    assert len(filtered['trends']) == 3
    assert filtered['companies'] == full['companies']
    assert filtered['overview'] == full['overview']
    assert client.get('/api/v1/dashboard?start_date=2026-10-12&end_date=2026-10-10').status_code == 422


def test_missing_local_never_silently_uses_demo(monkeypatch):
    import api.services.dashboard_service as service
    monkeypatch.setattr(service, 'load_dashboard_data', lambda _: web_demo_bundle())
    with pytest.raises(Exception) as exc:
        select_bundle('local', web_demo_bundle())
    assert exc.value.status_code == 503


def test_server_pagination_filter_sort(client):
    response = client.get('/api/v1/dashboard/records/companies?mode=demo&limit=2&offset=2&sort=-total_postings')
    assert response.status_code == 200
    assert len(response.json()['data']) == 2
    assert response.json()['meta']['total'] == 10
    assert response.json()['meta']['has_next']
    filtered = client.get('/api/v1/dashboard/records/skills?mode=demo&search=Python').json()
    assert [r['skill_name'] for r in filtered['data']] == ['Python']
    assert client.get('/api/v1/dashboard/records/companies?mode=demo&sort=unsupported').status_code == 400


def test_new_routes_require_existing_auth(client, monkeypatch):
    import api.config
    monkeypatch.setattr(api.config, 'API_KEY', 'test-key')
    for path in ['/api/v1/dashboard', '/api/v1/monitoring', '/api/v1/dashboard/records/skills']:
        assert client.get(path).status_code == 401
        assert client.get(path, headers={'X-API-Key':'test-key'}).status_code == 200


def test_missing_monitoring_is_empty_read_only(client, monkeypatch, tmp_path):
    import api.routes.dashboard as route
    path = tmp_path/'absent.db'
    monkeypatch.setattr(route,'MONITORING_DB_PATH',path)
    body = client.get('/api/v1/monitoring').json()
    assert not body['available']
    assert body['alerts'] == []
    assert not path.exists()


def test_monitoring_reads_persisted_non_demo_and_redacts_evidence(client, monkeypatch, tmp_path):
    import api.routes.dashboard as route
    from monitoring.storage.local_store import LocalMonitoringStore
    from monitoring.models import MonitoringSnapshot, ComponentHealthSummary, MonitoringObservation
    from monitoring.severity import MonitoringMode, CheckStatus
    path=tmp_path/'monitor.db'
    store=LocalMonitoringStore(path)
    snapshot=MonitoringSnapshot(snapshot_id='real', mode=MonitoringMode.OFFLINE, summary=ComponentHealthSummary(total_checks=1),
        observations=[MonitoringObservation(check_id='check',check_name='A real check',component='api',message='secret free-form text',evidence={'token':'secret'})])
    store.save_snapshot(snapshot)
    store.save_snapshot(MonitoringSnapshot(snapshot_id='demo', mode=MonitoringMode.DEMO, summary=ComponentHealthSummary()))
    monkeypatch.setattr(route,'MONITORING_DB_PATH',path)
    before=path.read_bytes()
    response=client.get('/api/v1/monitoring')
    assert response.status_code == 200
    body=response.json()
    assert body['snapshot']['snapshot_id'] == 'real'
    assert 'secret' not in response.text
    assert body['platform_uptime'] is None
    assert path.read_bytes() == before


def test_explicit_demo_remains_available_when_server_data_is_unready(client, monkeypatch):
    import api.routes.dashboard as route
    from fastapi import HTTPException
    def unavailable():
        raise HTTPException(503, 'Server data unavailable')
    monkeypatch.setattr(route, 'get_data_bundle', unavailable)
    assert client.get('/api/v1/dashboard').status_code == 503
    assert client.get('/api/v1/dashboard?mode=demo').status_code == 200


def test_live_status_remains_readable_without_job_data(client, monkeypatch, tmp_path):
    import dashboard.config
    monkeypatch.setattr(dashboard.config, 'CACHE_DIR', tmp_path)
    assert client.get('/api/v1/live/status').json()['state'] == 'NOT_STARTED'
    (tmp_path/'live_status.json').write_text(__import__('json').dumps({
        'state':'BLOCKED','message':'Feeds blocked','sources':[{'source':'arbeitnow','error':'NETWORK_POLICY','secret':'must-not-leak'}],
        'secret':'must-not-leak'}))
    response=client.get('/api/v1/live/status')
    assert response.status_code==200
    assert response.json()['state']=='BLOCKED'
    assert 'must-not-leak' not in response.text
