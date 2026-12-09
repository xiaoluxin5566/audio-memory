import asyncio
import json
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select

from audio_memory.analysis.daily_insight_runner import DailyInsightRunner
from audio_memory.analysis.pipeline_identity import DAILY_INSIGHT_PIPELINE_KIND
from audio_memory.analysis.publisher import AnalysisPublisher
from audio_memory.analysis.single_report_runner import SingleReportRunner
from audio_memory.analysis.task_coordinator import AnalysisRequest, AnalysisTaskCoordinator
from audio_memory.analysis.version_runner_router import VersionRunnerRouter
from audio_memory.api.daily_insights import router
from audio_memory.config import AppPaths
from audio_memory.db import Database
from audio_memory.models import AnalysisJob, JobFile, Transcript
from audio_memory.recall.rrc.daily_insights import DailyInsights


class Providers:
    async def snapshot_active_with_generation(self):
        return SimpleNamespace(provider_id='deepseek', model_id='deepseek-v4-flash'), 1

    async def credential_generation(self, provider):
        assert provider == 'deepseek'
        return 1


class Model:
    def __init__(self):
        self.calls = []

    async def generate_markdown(self, provider, **options):
        self.calls.append('profile')
        assert provider == 'deepseek'
        assert '【阅读与归属】' in options['system']
        return ('# 基本身份\n\n# 婚姻家庭\n\n# 职业经历\n\n# 兴趣偏好\n\n# 近期关注\n'
                '- 【工作】我在追踪评审准备。（最近确认：2026-11-21）')

    async def generate(self, provider, **options):
        payload = json.loads(options['user'])
        if '逐字稿' in payload:
            self.calls.append('editor')
            item = next(key for key, line in payload['当天画像'].items() if line.startswith('- '))
            assert any('评审' in line for line in payload['逐字稿'].values())
            assert '我在追踪评审准备' in payload['当天画像'][item]
            return json.dumps({'events': [{'id': 'E1', 'scene': '工作沟通', 'evidence': [
                {'segment_id': 'L1'}], 'profile_ids': [item]}]})
        self.calls.append('writer')
        assert len(payload['当天画像']) == 1
        assert '我在追踪评审准备' in next(iter(payload['当天画像'].values()))
        return json.dumps({'cards': [{'event_id': 'E1', 'scene': '工作沟通', 'title': '评审准备',
                                     'recap': '准备材料', 'insight': '列出比较维度', 'solution': '形成一页对照表'}]})


@pytest.mark.asyncio
async def test_transcript_upload_publishes_profile_then_v14_cards(tmp_path):
    model = Model()
    path = tmp_path / 'day.json'
    service = DailyInsights(path, model, Providers())
    app = FastAPI()
    app.state.daily_insights = service
    app.include_router(router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
        upload = f'/api/daily-insights/transcripts/{uuid4()}'
        data = {'date': '2026-11-21', 'content': '我：准备评审。'}
        assert (await client.put(upload, json=data)).status_code == 202
        await asyncio.wait_for(service.task, 2)
        rows = (await client.get('/api/daily-insights')).json()
        assert rows[0]['cards'][0]['title'] == '评审准备'
        assert rows[0]['prompt_version'] == 'V1.4'
        assert (await client.get('/api/daily-insights/profile')).json()['days'][0]['date'] == '2026-11-21'
        assert (await client.put(upload, json=data)).status_code == 202
        assert model.calls == ['profile', 'editor', 'writer']
    reopened = DailyInsights(path, model, Providers())
    assert reopened.feed() == rows
    await reopened.clear()
    assert reopened.feed() == [] and reopened.profiles()['days'] == []


@pytest.mark.asyncio
async def test_audio_transcript_uses_new_default_queue_and_publishes(tmp_path):
    paths = AppPaths.from_roots(tmp_path / 'data')
    paths.ensure_directories()
    db = Database(paths.database)
    await db.create_schema()
    providers, model = Providers(), Model()
    service = DailyInsights(paths.runtime / 'daily.json', model, providers)
    publisher = AnalysisPublisher(db, paths)
    legacy = SingleReportRunner(database=db, provider=model, publisher=publisher, generation_source=providers)
    runner = VersionRunnerRouter(database=db, runners={DAILY_INSIGHT_PIPELINE_KIND: DailyInsightRunner(legacy, service)})
    coordinator = AnalysisTaskCoordinator(db)
    job_id, file_id = str(uuid4()), str(uuid4())
    staged_dir = paths.staging / job_id
    staged_dir.mkdir()
    audio = staged_dir / 'fixture.mp3'
    audio.write_bytes(b'fixture')
    try:
        async with db.session() as session:
            session.add(AnalysisJob(id=job_id, stage='analyzing', provider_id='deepseek', model_id='deepseek-v4-flash'))
            await session.flush()
            session.add(JobFile(id=file_id, job_id=job_id, original_name=audio.name, extension='.mp3', size_bytes=7,
                                sha256='0' * 64, position=0, temporary_path=str(audio), recording_started_at='2026-11-21T09:00:00+08:00'))
            await session.flush()
            session.add(Transcript(id=str(uuid4()), job_file_id=file_id, segment_index=0, speaker_id='speaker_0',
                                   start_ms=0, end_ms=1000, text='准备评审。', risk_classified=True, is_reliable=True))
            await session.commit()
        await coordinator.start(runner)
        await coordinator.submit_new_upload(AnalysisRequest(
            source_job_id=job_id, source_batch_id=None, provider_id='deepseek', model_id='deepseek-v4-flash',
            credential_generation=1, prompt_snapshot={}, profile_snapshot=[], priority=0,
            pipeline_kind=DAILY_INSIGHT_PIPELINE_KIND,
        ))
        async with asyncio.timeout(5):
            while True:
                async with db.session() as session:
                    stage = await session.scalar(select(AnalysisJob.stage).where(AnalysisJob.id == job_id))
                if stage in {'completed', 'failed'}:
                    break
                await asyncio.sleep(0.025)
        assert stage == 'completed'
        assert model.calls == ['profile', 'editor', 'writer']
        assert service.feed()[0]['status'] == 'ready'
        assert service.data['inputs']['audio:' + job_id] == {'2026-11-21': '身份未确认：准备评审。'}
    finally:
        await coordinator.close()
        await db.dispose()
