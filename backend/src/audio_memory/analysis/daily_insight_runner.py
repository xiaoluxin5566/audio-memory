from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from audio_memory.analysis.markdown_report import MarkdownReportResult
from audio_memory.models import AnalysisJob


def audio_days(transcript, upload_date):
    grouped = defaultdict(list)
    for segment in transcript:
        day = upload_date
        recorded = segment['recording_started_at']
        if recorded:
            try:
                started = datetime.fromisoformat(recorded)
                if segment['timezone']:
                    zone = ZoneInfo(segment['timezone'])
                    started = started.astimezone(zone) if started.tzinfo else started.replace(tzinfo=zone)
                start = started + timedelta(milliseconds=segment['start_ms'])
                day = start.date().isoformat()
            except (ValueError, ZoneInfoNotFoundError):
                pass
        text = ' '.join(segment['text'].splitlines()).strip()
        if not text:
            continue
        speaker = segment['speaker_id']
        label = '我' if speaker in {'我', '我（声纹匹配）'} else '身份未确认'
        grouped[day].append(f"{label}：{text}")
    return {day: '\n'.join(lines) for day, lines in grouped.items()}


def history_report(days, feed):
    content = ['# 每日洞察']
    for row in sorted(feed, key=lambda item: item['date']):
        if row['date'] not in days or row['status'] != 'ready':
            continue
        content.append(f"## {row['date']}")
        if not row['cards']:
            content.append('本日没有达到选题标准的洞察。')
        for card in row['cards']:
            content.extend([f"### {card['title']}", card['recap'], card['insight'], card['solution']])
            content.extend(f"- [{source['title']}]({source['url']})" for source in card['sources'])
    if len(content) == 1:
        content.append('本次录音没有可靠转写可用于生成洞察。')
    return MarkdownReportResult.from_markdown('\n\n'.join(content))


class DailyInsightRunner:
    def __init__(self, existing_runner, daily_insights):
        self.runner = existing_runner
        self.daily = daily_insights

    async def run(self, version_id, worker_owner_id=None):
        version = await self.runner._version(version_id, worker_owner_id)
        job_id = version.source_job_id
        transcript = await self.runner._transcript(job_id)
        async with self.runner.database.session() as session:
            job = await session.get(AnalysisJob, job_id)
            upload_date = datetime.fromisoformat(job.created_at).astimezone().date().isoformat()
        days = audio_days(transcript, upload_date)
        if days:
            self.daily.register('audio:' + job_id, days)
            await self.daily.generate(
                provider=version.provider_id, model=version.model_id,
                generation=version.credential_generation,
            )
        return await self.runner.publisher.publish(
            version.id, history_report(days, self.daily.feed()), [], worker_owner_id=worker_owner_id,
        )
