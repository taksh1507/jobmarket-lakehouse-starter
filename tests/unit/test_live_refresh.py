"""Fixture-only transport tests; never publish test records to the real cache."""
import json
from datetime import datetime, timezone
import httpx
import pytest
from dashboard.data.loader import load_from_parquet_dir
from jobmarket.live.refresh import LiveRefresh


def handler(request):
    if request.url.host == 'www.arbeitnow.com':
        return httpx.Response(200,json={'data':[{'slug':'test-a','title':'Python Engineer','company_name':'Fixture Employer A',
            'description':'Python SQL AWS','remote':True,'created_at':int(datetime.now(timezone.utc).timestamp()),
            'url':'https://example.test/a','tags':['Python']}], 'links': {'next':'https://www.arbeitnow.com/api/job-board-api?page=2'}})
    return httpx.Response(200,json={'jobs':[{'id':123,'title':'SQL Engineer','company_name':'Fixture Employer B',
        'description':'SQL Python','candidate_required_location':'Worldwide','publication_date':datetime.now(timezone.utc).isoformat(),
        'url':'https://example.test/b','tags':['SQL']}]})


@pytest.mark.asyncio
async def test_real_pipeline_projection_and_atomic_generation(tmp_path):
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        status=await LiveRefresh(tmp_path,client=client,sources=('arbeitnow','remotive'),boards={}).refresh()
    assert status['state']=='LIVE', status
    assert status['records']==2
    pointer=json.loads((tmp_path/'current.json').read_text())
    assert pointer['mode']=='live_public'
    datasets,manifest=load_from_parquet_dir(__import__('pathlib').Path(pointer['generation_path']))
    assert datasets['gold_source_posting_distribution'].total_postings.sum()==2
    assert datasets['gold_company_hiring_volume'].total_postings.sum()==2
    assert datasets['gold_salary_benchmarks'].empty
    assert 'currency' in datasets['gold_salary_benchmarks'].columns
    assert len(manifest['artifact_sha256'])==10
    import hashlib
    for name,digest in manifest['artifact_sha256'].items():
        artifact=__import__('pathlib').Path(pointer['generation_path'])/f'{name}.parquet'
        assert hashlib.sha256(artifact.read_bytes()).hexdigest()==digest
    assert all(len(s['sha256'])==64 for s in manifest['provenance'])
    assert manifest['provenance'][0]['additional_pages']
    assert len(list((tmp_path/'bronze').rglob('payload.json')))==2


@pytest.mark.asyncio
async def test_network_failure_never_publishes_or_overwrites_last_good(tmp_path):
    pointer=tmp_path/'current.json'; pointer.write_text('{"generation":"previous-good"}')
    before=pointer.read_bytes()
    def denied(request):
        raise httpx.ProxyError('403 Forbidden')
    async with httpx.AsyncClient(transport=httpx.MockTransport(denied)) as client:
        status=await LiveRefresh(tmp_path,client=client,sources=('arbeitnow','remotive'),boards={}).refresh()
    assert status['state']=='BLOCKED'
    assert pointer.read_bytes()==before
    assert all('NETWORK_POLICY' in s['error'] for s in status['sources'])
    assert status['last_success_at'] is None


@pytest.mark.asyncio
async def test_partial_feed_failure_retains_generation(tmp_path):
    def partial(request):
        if request.url.host=='remotive.com':return httpx.Response(503)
        return handler(request)
    async with httpx.AsyncClient(transport=httpx.MockTransport(partial)) as client:
        status=await LiveRefresh(tmp_path,client=client,sources=('arbeitnow','remotive'),boards={}).refresh()
    assert status['state']=='BLOCKED'
    assert not (tmp_path/'current.json').exists()
    assert len(list((tmp_path/'bronze').rglob('payload.json')))==1


def test_live_service_never_falls_back_to_demo(monkeypatch):
    import api.services.data_service as module
    from api.services.dashboard_service import web_demo_bundle
    monkeypatch.setattr(module,'load_dashboard_data', lambda mode: web_demo_bundle())
    service=module.DataService(mode='live')
    assert not service.is_ready
    with pytest.raises(Exception):service.get_bundle()


def test_existing_api_auto_reloads_new_atomic_pointer(monkeypatch, tmp_path):
    import api.services.data_service as module
    from dataclasses import replace
    from api.services.dashboard_service import web_demo_bundle
    marker=tmp_path/'current.json'
    monkeypatch.setattr(module,'CURRENT_JSON',marker)
    monkeypatch.setattr(module,'LOCAL_GOLD_DIR',tmp_path/'unused')
    # A temporary fixture projection simulates new committed generations.
    state={'id':'real-projection-one'}
    monkeypatch.setattr(module,'load_dashboard_data',lambda mode:replace(web_demo_bundle(),cache_mode='live_public',generation_id=state['id']))
    service=module.DataService(mode='live')
    assert service.get_bundle().generation_id=='real-projection-one'
    state['id']='real-projection-two';marker.write_text('{"generation":"two"}')
    service._last_refresh_check=0
    assert service.get_bundle().generation_id=='real-projection-two'


@pytest.mark.asyncio
async def test_failed_refresh_retains_successful_generation_and_reports_degraded(tmp_path):
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        first=await LiveRefresh(tmp_path,client=client,sources=('arbeitnow','remotive'),boards={}).refresh()
    pointer=(tmp_path/'current.json').read_bytes()
    def failed(request):return httpx.Response(503)
    async with httpx.AsyncClient(transport=httpx.MockTransport(failed)) as client:
        status=await LiveRefresh(tmp_path,client=client,sources=('arbeitnow','remotive'),boards={}).refresh()
    assert status['state']=='DEGRADED'
    assert status['last_success_at']==first['last_success_at']
    assert status['generation_id']==first['generation_id']
    assert (tmp_path/'current.json').read_bytes()==pointer


@pytest.mark.asyncio
async def test_quality_gate_blocks_publication_without_weakening_rules(tmp_path):
    def broken_records(request):
        response=handler(request)
        body=response.json()
        for job in body.get('data',body.get('jobs',[])):
            job.update(description='',url='',company_name='')
        return httpx.Response(200,json=body)
    async with httpx.AsyncClient(transport=httpx.MockTransport(broken_records)) as client:
        status=await LiveRefresh(tmp_path,client=client,sources=('arbeitnow','remotive'),boards={}).refresh()
    assert status['state']=='BLOCKED'
    assert 'quality gate' in status['message']
    assert not (tmp_path/'current.json').exists()


@pytest.mark.asyncio
async def test_reliability_keeps_history_and_shows_failed_sources(tmp_path):
    def one_feed_down(request):
        if request.url.host=='himalayas.app':return httpx.Response(503)
        return handler(request)
    sources=('arbeitnow','remotive','himalayas')
    async with httpx.AsyncClient(transport=httpx.MockTransport(one_feed_down)) as client:
        for _ in range(2):
            status=await LiveRefresh(tmp_path,client=client,sources=sources,boards={}).refresh()
    assert status['state']=='LIVE', status
    pointer=json.loads((tmp_path/'current.json').read_text())
    datasets,_=load_from_parquet_dir(__import__('pathlib').Path(pointer['generation_path']))
    rows={r['source']:r for r in datasets['gold_source_reliability'].to_dict('records')}
    assert (rows['himalayas']['total_runs'],rows['himalayas']['uptime_pct'])==(2,0.0)
    assert (rows['arbeitnow']['total_runs'],rows['arbeitnow']['uptime_pct'])==(2,100.0)
