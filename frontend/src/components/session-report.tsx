import { ScoreBars, ScoreRing } from '@/components/score';
import type { Report } from '@/lib/feedback';

const heading = 'text-label-md';
const body = 'text-paragraph-md text-text-sub-600';

export function SessionReport({ report }: { report: Report }) {
  if (report.too_short)
    return (
      <section aria-label='Report'>
        <h2 className='text-title-h5'>Not enough to score yet</h2>
        <p className={`mt-2 ${body}`}>Say a few full sentences next time and you’ll get a report here.</p>
      </section>
    );

  return (
    <section aria-label='Report' className='space-y-12'>
      <div className='flex items-start gap-6'>
        <ScoreRing value={report.overall} label='Overall score' />
        <div>
          <h2 className='text-title-h5'>Your report</h2>
          {report.summary && <p className={`mt-2 text-pretty ${body}`}>{report.summary}</p>}
        </div>
      </div>

      <div>
        <h3 className={`mb-5 ${heading}`}>How you did</h3>
        <ScoreBars parts={report.parts} delivery={report.delivery} />
      </div>

      <div>
        <h3 className={heading}>Skills for this scene</h3>
        <ul className='divide-y divide-stroke-soft-200'>
          {report.skills.map((skill) => (
            <li key={skill.name} className='flex gap-5 py-5'>
              <ScoreRing value={skill.score} size='48' label={skill.name} />
              <div className='min-w-0'>
                <p className='text-label-sm'>{skill.name}</p>
                {skill.quote && <p className='script mt-1.5 text-[1.0625rem] leading-7'>“{skill.quote}”</p>}
                <p className='mt-1.5 text-paragraph-sm text-text-sub-600'>{skill.advice}</p>
              </div>
            </li>
          ))}
        </ul>
      </div>

      <div>
        <h3 className={heading}>Grammar</h3>
        {report.parts.grammar === null ? (
          <p className={`mt-2 ${body}`}>Grammar couldn’t be checked this time.</p>
        ) : report.corrections.length === 0 ? (
          <p className={`mt-2 ${body}`}>No mistakes found.</p>
        ) : (
          <ul className='divide-y divide-stroke-soft-200'>
            {report.corrections.map((item) => (
              <li key={`${item.said} ${item.better}`} className='py-4'>
                <p className='script text-[1.0625rem] leading-7'>
                  <span className='sr-only'>You said: </span>
                  <del className='text-text-sub-600 decoration-error-base'>{item.said}</del>
                  <span className='sr-only'>. Better: </span>
                  <ins className='ml-3 font-medium text-primary-base no-underline'>{item.better}</ins>
                </p>
                <p className='mt-1 text-paragraph-sm text-text-sub-600'>In “{item.sentence}”</p>
              </li>
            ))}
          </ul>
        )}
      </div>

      {report.next_drill && (
        <div>
          <h3 className={heading}>Try this next</h3>
          <p className={`mt-2 text-pretty ${body}`}>{report.next_drill}</p>
        </div>
      )}
    </section>
  );
}
