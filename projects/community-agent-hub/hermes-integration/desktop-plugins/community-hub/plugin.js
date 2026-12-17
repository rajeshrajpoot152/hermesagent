/**
 * Hermes Desktop UI Plugin: Multi-Company Community Engagement Hub
 * Standalone desktop plugin in $HERMES_HOME/desktop-plugins/community-hub/plugin.js
 * Talks to /api/plugins/community-hub/* via ctx.rest().
 */

import {
  PALETTE_AREA,
  ROUTES_AREA,
  SIDEBAR_NAV_AREA,
  STATUSBAR_AREAS,
  host,
  useQuery,
  useQueryClient
} from '@hermes/plugin-sdk'
import { useState } from 'react'
import { jsx, jsxs } from 'react/jsx-runtime'

const ROUTE = '/community-hub'

const boxStyle = {
  border: '1px solid var(--ui-stroke-secondary, rgba(128,128,128,0.28))',
  borderRadius: '10px',
  padding: '14px',
  marginBottom: '14px'
}

const inputStyle = {
  width: '100%',
  padding: '7px 10px',
  borderRadius: '7px',
  border: '1px solid var(--ui-stroke-secondary, rgba(128,128,128,0.35))',
  background: 'transparent',
  color: 'inherit',
  fontSize: '13px',
  boxSizing: 'border-box'
}

const btnStyle = (active = false) => ({
  padding: '7px 13px',
  borderRadius: '7px',
  border: '1px solid var(--ui-stroke-secondary, rgba(128,128,128,0.35))',
  background: active ? 'var(--ui-accent, #f5b942)' : 'transparent',
  color: active ? '#111' : 'inherit',
  fontWeight: 600,
  fontSize: '12.5px',
  cursor: 'pointer'
})

const labelStyle = {
  display: 'block',
  fontSize: '11.5px',
  color: 'var(--ui-text-tertiary, rgba(160,160,160,0.9))',
  marginTop: '9px',
  marginBottom: '4px'
}

function Pill({ text, tone }) {
  const color =
    tone === 'good'
      ? 'var(--ui-status-success, #34d399)'
      : tone === 'bad'
        ? 'var(--ui-status-error, #f87171)'
        : tone === 'warn'
          ? 'var(--ui-accent, #f5b942)'
          : 'var(--ui-text-secondary, inherit)'
  return jsx('span', {
    style: {
      display: 'inline-block',
      padding: '2px 8px',
      borderRadius: '999px',
      fontSize: '11px',
      fontWeight: 600,
      border: '1px solid var(--ui-stroke-secondary, rgba(128,128,128,0.3))',
      color,
      marginRight: '6px'
    },
    children: text
  })
}

function StatusChip({ ctx }) {
  const { data } = useQuery({
    queryKey: ['community-hub', 'overview'],
    queryFn: () => ctx.rest('/overview'),
    refetchInterval: 15000,
    retry: false
  })
  const pending = data?.totals?.pending_replies ?? 0
  const companies = data?.totals?.companies ?? 0

  return jsx('button', {
    type: 'button',
    onClick: () => host.navigate(ROUTE),
    title: 'Open Multi-Company Community Engagement Hub',
    style: {
      background: 'transparent',
      border: 0,
      color: 'var(--ui-text-tertiary)',
      cursor: 'pointer',
      fontSize: '11px',
      padding: '0 6px',
      height: '100%'
    },
    children: pending > 0 ? `Hub: ${companies}co · ${pending} pending` : `Hub: ${companies}co`
  })
}

function CommunityHubPage({ ctx }) {
  const qc = useQueryClient()
  const [tab, setTab] = useState('overview')

  // Forms state
  const [cForm, setCForm] = useState({ name: '', website: '', tagline: '', profile_summary: '', brand_voice: 'helpful, honest, concise', policies: 'Help first; never spam.', pricing_summary: '' })
  const [pForm, setPForm] = useState({ company_id: '', name: '', category: 'Online Tool', url: '', keywords: '', description: '', faqs: '' })
  const [tForm, setTForm] = useState({ company_id: '', category: 'user_teaching', teaching: '' })
  const [aForm, setAForm] = useState({ company_id: '', project_id: '', platform: 'linkedin', account_handle: '', auth_mode: 'manual_assist', credential_env_var: '', target_identifier: '', daily_post_cap: 1, auto_publish: false })
  const [mForm, setMForm] = useState({ company_id: '', platform: 'reddit', name: '', url: '', rules_notes: '' })
  const [zForm, setZForm] = useState({ platform: 'reddit', community_name: '', company_id: '', thread_title: '', inbound_message: '', thread_url: '' })
  const [kCompany, setKCompany] = useState('')
  const [kProject, setKProject] = useState('')
  const [kSearchSource, setKSearchSource] = useState('gsc')
  const [kSearchRaw, setKSearchRaw] = useState('')
  const [kProjRaw, setKProjRaw] = useState('')
  const [kOldPlat, setKOldPlat] = useState('linkedin')
  const [kOldRaw, setKOldRaw] = useState('')
  const [bulkJson, setBulkJson] = useState('')
  const [dGenCompany, setDGenCompany] = useState('')
  const [dGenProject, setDGenProject] = useState('')
  const [dAutoPub, setDAutoPub] = useState(false)
  const [dFilterCompany, setDFilterCompany] = useState('')
  const [dFilterProject, setDFilterProject] = useState('')
  const [dFilterStatus, setDFilterStatus] = useState('')
  const [postEdits, setPostEdits] = useState({})
  const [waForm, setWaForm] = useState({ company_id: '', from_phone: '', customer_name: '', message_text: '' })
  const [waEdits, setWaEdits] = useState({})
  const [analyzeOut, setAnalyzeOut] = useState(null)
  const [draftEdits, setDraftEdits] = useState({})
  const [filterCompany, setFilterCompany] = useState('')
  const [filterStatus, setFilterStatus] = useState('')

  const qOverview = useQuery({ queryKey: ['community-hub', 'overview'], queryFn: () => ctx.rest('/overview'), retry: false })
  const qCompanies = useQuery({ queryKey: ['community-hub', 'companies'], queryFn: () => ctx.rest('/companies'), retry: false })
  const qProjects = useQuery({ queryKey: ['community-hub', 'projects'], queryFn: () => ctx.rest('/projects'), retry: false })
  const qPlatforms = useQuery({ queryKey: ['community-hub', 'platforms'], queryFn: () => ctx.rest('/platforms'), retry: false })
  const qAccounts = useQuery({ queryKey: ['community-hub', 'accounts'], queryFn: () => ctx.rest('/accounts'), retry: false })
  const qCommunities = useQuery({ queryKey: ['community-hub', 'communities'], queryFn: () => ctx.rest('/communities'), retry: false })
  const qEngagements = useQuery({ queryKey: ['community-hub', 'engagements'], queryFn: () => ctx.rest('/engagements'), retry: false })
  const qPosts = useQuery({ queryKey: ['community-hub', 'posts'], queryFn: () => ctx.rest('/posts'), retry: false })
  const qWa = useQuery({ queryKey: ['community-hub', 'wa'], queryFn: () => ctx.rest('/whatsapp/inbox'), retry: false })
  const qHealth = useQuery({ queryKey: ['community-hub', 'health'], queryFn: () => ctx.rest('/health/accounts'), retry: false })
  const activeKnowCid = kCompany || (qCompanies.data?.companies?.[0]?.id || '')
  const qKnowledge = useQuery({
    queryKey: ['community-hub', 'knowledge', activeKnowCid, kProject],
    queryFn: () => ctx.rest(`/companies/${activeKnowCid}/knowledge${kProject ? `?project_id=${kProject}` : ''}`),
    enabled: Boolean(activeKnowCid),
    retry: false
  })

  const invalidateAll = () => {
    qc.invalidateQueries({ queryKey: ['community-hub'] })
  }

  if (qOverview.isError) {
    return jsxs('div', {
      style: { padding: '24px', maxWidth: '820px' },
      children: [
        jsx('h2', { style: { marginTop: 0 }, children: 'Community Hub Backend Not Mounted Yet' }),
        jsx('p', {
          style: { color: 'var(--ui-text-secondary)' },
          children: `Hermes Desktop needs one restart so the newly enabled 'community-hub' plugin backend loads (${qOverview.error?.message || '404'}). Close and reopen Hermes Desktop, then click Retry.`
        }),
        jsx('button', { type: 'button', style: btnStyle(true), onClick: invalidateAll, children: 'Retry' })
      ]
    })
  }

  const overview = qOverview.data
  const companies = qCompanies.data?.companies || []
  const allProjects = qProjects.data?.projects || []
  const platforms = qPlatforms.data?.platforms || []
  const accounts = qAccounts.data?.accounts || []
  const communities = qCommunities.data?.communities || []
  const knowledge = qKnowledge.data
  const waMessages = qWa.data?.messages || []
  const health = qHealth.data
  const dailyPosts = (qPosts.data?.posts || []).filter(p => {
    if (dFilterCompany && p.company_id !== dFilterCompany) return false
    if (dFilterProject && String(p.project_id || '') !== String(dFilterProject)) return false
    if (dFilterStatus && p.status !== dFilterStatus) return false
    return true
  })
  const engagements = (qEngagements.data?.engagements || []).filter(e => {
    if (filterCompany && e.company_id !== filterCompany) return false
    if (filterStatus && e.status !== filterStatus) return false
    return true
  })

  const firstCompanyId = companies[0]?.id || ''
  const totals = overview?.totals || {}

  async function runAction(fn, okMsg) {
    try {
      await fn()
      if (okMsg) host.notify({ kind: 'info', message: okMsg })
      invalidateAll()
    } catch (err) {
      host.notify({ kind: 'error', message: err?.message || String(err) })
    }
  }

  const kpiCards = [
    ['Companies', totals.companies ?? 0],
    ['Projects', totals.projects_count ?? 0],
    ['SEO Insights', totals.search_insights_count ?? 0],
    ['Draft Posts', totals.draft_posts ?? 0],
    ['Published', totals.published_posts ?? 0],
    ['WA Pending', totals.whatsapp_pending ?? 0],
    ['Pending Replies', totals.pending_replies ?? 0],
    ['Self-Lessons', totals.self_improvement_lessons ?? 0]
  ]

  const compName = id => companies.find(c => c.id === id)?.name || id

  return jsxs('div', {
    style: { padding: '18px 22px 48px', overflowY: 'auto', height: '100%' },
    children: [
      // Header
      jsxs('div', {
        style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px', marginBottom: '14px' },
        children: [
          jsxs('div', {
            children: [
              jsx('h2', { style: { margin: 0, fontSize: '18px' }, children: 'Multi-Company Community Engagement Hub' }),
              jsx('div', {
                style: { fontSize: '12px', color: 'var(--ui-text-tertiary)' },
                children: 'Isolated Companies · Bound Social Accounts · Smart Matching · Self-Improving Agents'
              })
            ]
          }),
          jsxs('div', {
            style: { display: 'flex', gap: '8px', alignItems: 'center' },
            children: [
              jsx(Pill, { text: 'Strict Isolation', tone: 'good' }),
              jsx('button', {
                type: 'button',
                style: btnStyle(false),
                onClick: () => runAction(() => ctx.rest('/companies/clear-samples', { method: 'POST', body: {} }), 'Cleared sample companies'),
                children: 'Clear Samples'
              }),
              jsx('button', { type: 'button', style: btnStyle(false), onClick: invalidateAll, children: 'Refresh' })
            ]
          })
        ]
      }),

      // One-Click Control Center
      jsxs('div', {
        style: { ...boxStyle, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' },
        children: [
          jsxs('div', {
            children: [
              jsx('b', { style: { fontSize: '13.5px' }, children: 'One-Click Control Center' }),
              jsx('div', { style: { fontSize: '11.5px', color: 'var(--ui-text-tertiary)' }, children: 'Per-company & per-project isolated automation.' })
            ]
          }),
          jsxs('div', {
            style: { display: 'flex', gap: '8px', flexWrap: 'wrap' },
            children: [
              jsx('button', {
                type: 'button',
                style: btnStyle(true),
                onClick: () => runAction(async () => {
                  const res = await ctx.rest('/one-click/run-all', { method: 'POST', body: { company_id: dGenCompany || null, project_id: dGenProject ? parseInt(dGenProject, 10) : null, allow_auto_publish: dAutoPub } })
                  host.notify({ kind: 'info', message: `Cycle done: ${res.total_created} post(s), ${res.inbox_sync?.files_processed || 0} inbox file(s)` })
                }),
                children: '⚡ Run Full Daily Cycle'
              }),
              jsx('button', {
                type: 'button',
                style: btnStyle(false),
                onClick: () => runAction(async () => {
                  const res = await ctx.rest('/one-click/publish-safe', { method: 'POST', body: { company_id: dFilterCompany || null, project_id: dFilterProject ? parseInt(dFilterProject, 10) : null } })
                  host.notify({ kind: 'info', message: `Published ${res.published_count} safe API post(s), skipped ${res.skipped_count}` })
                }),
                children: '🚀 Publish All Safe APIs'
              }),
              jsx('button', {
                type: 'button',
                style: btnStyle(false),
                onClick: () => runAction(async () => {
                  const res = await ctx.rest('/one-click/send-whatsapp', { method: 'POST', body: {} })
                  host.notify({ kind: 'info', message: `Sent ${res.sent_count} WhatsApp reply(s)` })
                }),
                children: '💬 Send Approved WhatsApp'
              }),
              jsx('button', {
                type: 'button',
                style: btnStyle(false),
                onClick: () => runAction(async () => {
                  const res = await ctx.rest('/inbox/sync', { method: 'POST', body: {} })
                  host.notify({ kind: 'info', message: `Synced ${res.files_processed} dropped file(s)` })
                }),
                children: '📂 Sync Inboxes'
              })
            ]
          })
        ]
      }),

      // Tabs
      jsxs('div', {
        style: { display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '16px' },
        children: [
          ['overview', 'Overview & Reports'],
          ['companies', 'Companies, Projects & Bulk'],
          ['knowledge', 'Master Data (Per Project)'],
          ['daily', `Daily Posts (${totals.draft_posts ?? 0} draft)`],
          ['whatsapp', `WhatsApp Inbox (${totals.whatsapp_pending ?? 0})`],
          ['accounts', 'Accounts & Communities'],
          ['analyze', 'Analyze & Match'],
          ['queue', `Reply Queue (${totals.pending_replies ?? 0})`],
          ['health', `Health & Watchdog (${health?.warning_accounts ?? 0} warn)`]
        ].map(([id, label]) =>
          jsx('button', {
            key: id,
            type: 'button',
            style: btnStyle(tab === id),
            onClick: () => setTab(id),
            children: label
          })
        )
      }),

      // KPI Strip
      jsx('div', {
        style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(125px, 1fr))', gap: '10px', marginBottom: '16px' },
        children: kpiCards.map(([k, v]) =>
          jsxs('div', {
            key: k,
            style: { ...boxStyle, marginBottom: 0, padding: '10px 12px' },
            children: [
              jsx('div', { style: { fontSize: '11.5px', color: 'var(--ui-text-tertiary)' }, children: k }),
              jsx('div', { style: { fontSize: '20px', fontWeight: 700, color: 'var(--ui-accent, #f5b942)', marginTop: '2px' }, children: v })
            ]
          })
        )
      }),

      // TAB: OVERVIEW
      tab === 'overview' && jsxs('div', {
        children: [
          jsxs('div', {
            style: boxStyle,
            children: [
              jsx('h3', { style: { margin: '0 0 10px', fontSize: '14.5px' }, children: 'Company-wise Agent Status & Reports' }),
              jsx('div', {
                style: { overflowX: 'auto' },
                children: jsxs('table', {
                  style: { width: '100%', borderCollapse: 'collapse', fontSize: '12.5px' },
                  children: [
                    jsx('thead', {
                      children: jsx('tr', {
                        style: { textAlign: 'left', color: 'var(--ui-text-tertiary)', borderBottom: '1px solid var(--ui-stroke-secondary)' },
                        children: ['Company', 'Status', 'Products', 'Accounts', 'Communities', 'Chats', 'Pending', 'Approved', 'Links', 'Lessons', 'Action'].map(h =>
                          jsx('th', { key: h, style: { padding: '7px 8px' }, children: h })
                        )
                      })
                    }),
                    jsx('tbody', {
                      children: (overview?.company_reports || []).map(r => {
                        const c = r.company
                        const next = c.agent_status === 'active' ? 'paused' : 'active'
                        return jsxs('tr', {
                          key: c.id,
                          style: { borderBottom: '1px solid var(--ui-stroke-secondary)' },
                          children: [
                            jsxs('td', { style: { padding: '8px' }, children: [jsx('b', { children: c.name }), jsx('div', { style: { fontSize: '11px', color: 'var(--ui-text-tertiary)' }, children: c.website })] }),
                            jsx('td', { style: { padding: '8px' }, children: jsx(Pill, { text: c.agent_status, tone: c.agent_status === 'active' ? 'good' : 'warn' }) }),
                            jsx('td', { style: { padding: '8px' }, children: r.products_count }),
                            jsx('td', { style: { padding: '8px' }, children: r.accounts_count }),
                            jsx('td', { style: { padding: '8px' }, children: r.communities_count }),
                            jsx('td', { style: { padding: '8px' }, children: r.total_conversations }),
                            jsx('td', { style: { padding: '8px' }, children: r.pending_replies }),
                            jsx('td', { style: { padding: '8px' }, children: r.approved_or_sent }),
                            jsx('td', { style: { padding: '8px' }, children: r.shared_links }),
                            jsx('td', { style: { padding: '8px' }, children: r.learnings_count }),
                            jsxs('td', {
                              style: { padding: '8px', display: 'flex', gap: '6px' },
                              children: [
                                jsx('button', {
                                  type: 'button',
                                  style: btnStyle(false),
                                  onClick: () => runAction(() => ctx.rest(`/companies/${c.id}/status`, { method: 'POST', body: { status: next } })),
                                  children: c.agent_status === 'active' ? 'Pause' : 'Activate'
                                }),
                                jsx('button', {
                                  type: 'button',
                                  style: btnStyle(false),
                                  onClick: () => runAction(() => ctx.rest(`/companies/${c.id}`, { method: 'DELETE' }), `Deleted ${c.name}`),
                                  children: 'Delete'
                                })
                              ]
                            })
                          ]
                        })
                      })
                    })
                  ]
                })
              })
            ]
          }),
          jsxs('div', {
            style: boxStyle,
            children: [
              jsx('h3', { style: { margin: '0 0 10px', fontSize: '14.5px' }, children: `Supported Platforms & Compliance Policy (${platforms.length})` }),
              jsx('div', {
                style: { maxHeight: '280px', overflowY: 'auto' },
                children: platforms.map(p =>
                  jsxs('div', {
                    key: p.id,
                    style: { padding: '6px 0', borderBottom: '1px solid var(--ui-stroke-secondary)', fontSize: '12.5px' },
                    children: [
                      jsx('b', { children: p.name }),
                      ' ',
                      jsx(Pill, { text: p.default_mode, tone: p.default_mode === 'official_api' ? 'good' : 'warn' }),
                      jsx('div', { style: { fontSize: '11.5px', color: 'var(--ui-text-tertiary)' }, children: p.compliance_note })
                    ]
                  })
                )
              })
            ]
          })
        ]
      }),

      // TAB: COMPANIES, PRODUCTS & TEACH
      tab === 'companies' && jsxs('div', {
        children: [
          jsxs('div', {
            style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '14px' },
            children: [
              // Add Company
              jsxs('form', {
                style: boxStyle,
                onSubmit: e => {
                  e.preventDefault()
                  runAction(async () => {
                    await ctx.rest('/companies', { method: 'POST', body: cForm })
                    setCForm({ name: '', website: '', tagline: '', profile_summary: '', brand_voice: 'helpful, honest, concise', policies: 'Help first; never spam.', pricing_summary: '' })
                  }, 'Isolated company created!')
                },
                children: [
                  jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Add New Company' }),
                  jsx('label', { style: labelStyle, children: 'Company Name *' }),
                  jsx('input', { style: inputStyle, required: true, value: cForm.name, onChange: e => setCForm({ ...cForm, name: e.target.value }) }),
                  jsx('label', { style: labelStyle, children: 'Official Website' }),
                  jsx('input', { style: inputStyle, value: cForm.website, onChange: e => setCForm({ ...cForm, website: e.target.value }) }),
                  jsx('label', { style: labelStyle, children: 'Tagline / Keywords' }),
                  jsx('input', { style: inputStyle, value: cForm.tagline, onChange: e => setCForm({ ...cForm, tagline: e.target.value }) }),
                  jsx('label', { style: labelStyle, children: 'Profile Summary' }),
                  jsx('textarea', { style: inputStyle, value: cForm.profile_summary, onChange: e => setCForm({ ...cForm, profile_summary: e.target.value }) }),
                  jsx('label', { style: labelStyle, children: 'Brand Voice' }),
                  jsx('input', { style: inputStyle, value: cForm.brand_voice, onChange: e => setCForm({ ...cForm, brand_voice: e.target.value }) }),
                  jsx('button', { type: 'submit', style: { ...btnStyle(true), marginTop: '10px' }, children: 'Create Isolated Company' })
                ]
              }),

              // Add Product
              jsxs('form', {
                style: boxStyle,
                onSubmit: e => {
                  e.preventDefault()
                  const cid = pForm.company_id || firstCompanyId
                  runAction(async () => {
                    await ctx.rest(`/companies/${cid}/products`, { method: 'POST', body: pForm })
                    setPForm({ ...pForm, name: '', url: '', keywords: '', description: '', faqs: '' })
                  }, 'Product added!')
                },
                children: [
                  jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Add Product / Online Tool' }),
                  jsx('label', { style: labelStyle, children: 'Company *' }),
                  jsx('select', {
                    style: inputStyle,
                    value: pForm.company_id || firstCompanyId,
                    onChange: e => setPForm({ ...pForm, company_id: e.target.value }),
                    children: companies.map(c => jsx('option', { key: c.id, value: c.id, children: c.name }))
                  }),
                  jsx('label', { style: labelStyle, children: 'Product Name *' }),
                  jsx('input', { style: inputStyle, required: true, value: pForm.name, onChange: e => setPForm({ ...pForm, name: e.target.value }) }),
                  jsx('label', { style: labelStyle, children: 'Product URL' }),
                  jsx('input', { style: inputStyle, value: pForm.url, onChange: e => setPForm({ ...pForm, url: e.target.value }) }),
                  jsx('label', { style: labelStyle, children: 'Keywords (comma-separated) *' }),
                  jsx('input', { style: inputStyle, required: true, value: pForm.keywords, onChange: e => setPForm({ ...pForm, keywords: e.target.value }) }),
                  jsx('label', { style: labelStyle, children: 'Description & Features' }),
                  jsx('textarea', { style: inputStyle, value: pForm.description, onChange: e => setPForm({ ...pForm, description: e.target.value }) }),
                  jsx('button', { type: 'submit', style: { ...btnStyle(true), marginTop: '10px' }, children: 'Add Product' })
                ]
              })
            ]
          }),

          // Teach Agent
          jsxs('form', {
            style: boxStyle,
            onSubmit: e => {
              e.preventDefault()
              const cid = tForm.company_id || firstCompanyId
              runAction(async () => {
                await ctx.rest(`/companies/${cid}/teach`, { method: 'POST', body: tForm })
                setTForm({ ...tForm, teaching: '' })
              }, 'Saved teaching to isolated company memory!')
            },
            children: [
              jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Teach Company Agent (Isolated Self-Improvement)' }),
              jsx('label', { style: labelStyle, children: 'Company *' }),
              jsx('select', {
                style: inputStyle,
                value: tForm.company_id || firstCompanyId,
                onChange: e => setTForm({ ...tForm, company_id: e.target.value }),
                children: companies.map(c => jsx('option', { key: c.id, value: c.id, children: c.name }))
              }),
              jsx('label', { style: labelStyle, children: 'What should this company agent learn & remember? *' }),
              jsx('textarea', { style: inputStyle, required: true, value: tForm.teaching, onChange: e => setTForm({ ...tForm, teaching: e.target.value }) }),
              jsx('button', { type: 'submit', style: { ...btnStyle(true), marginTop: '10px' }, children: 'Save Teaching' })
            ]
          }),

          // Bulk Import Companies & Projects
          jsxs('form', {
            style: boxStyle,
            onSubmit: e => {
              e.preventDefault()
              runAction(async () => {
                const payload = JSON.parse(bulkJson)
                await ctx.rest('/bulk-import', { method: 'POST', body: payload })
                setBulkJson('')
              }, 'Bulk companies & projects imported!')
            },
            children: [
              jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'One-Click Bulk Onboard Companies & Projects (JSON)' }),
              jsx('textarea', { style: { ...inputStyle, minHeight: '75px' }, required: true, value: bulkJson, placeholder: '{"companies":[{"name":"My IT Co","website":"https://example.com","projects":[{"title":"ERP Suite","keywords":"erp,billing"}]}]}', onChange: e => setBulkJson(e.target.value) }),
              jsx('button', { type: 'submit', style: { ...btnStyle(true), marginTop: '10px' }, children: 'One-Click Bulk Import' })
            ]
          }),

          // Company Details
          companies.map(c =>
            jsxs('div', {
              key: c.id,
              style: boxStyle,
              children: [
                jsxs('div', {
                  style: { display: 'flex', justifyContent: 'space-between', alignItems: 'center' },
                  children: [
                    jsx('b', { children: `${c.name} (${c.id})` }),
                    jsx(Pill, { text: c.agent_status, tone: c.agent_status === 'active' ? 'good' : 'warn' })
                  ]
                }),
                jsx('div', { style: { fontSize: '12px', color: 'var(--ui-text-tertiary)', marginTop: '4px' }, children: `Voice: ${c.brand_voice}` }),
                jsxs('div', { style: { marginTop: '8px', fontSize: '12.5px' }, children: ['Separate Projects: ', allProjects.filter(pr => pr.company_id === c.id).map(pr => jsx(Pill, { key: pr.id, text: pr.title, tone: 'good' }))] }),
                jsxs('div', { style: { marginTop: '6px', fontSize: '12.5px' }, children: ['Products: ', (c.products || []).map(p => jsx(Pill, { key: p.id, text: p.name }))] }),
                jsx('div', {
                  style: { marginTop: '8px', fontSize: '12px' },
                  children: (c.learnings || []).slice(0, 4).map(l =>
                    jsx('div', { key: l.id, style: { padding: '5px 8px', marginTop: '4px', borderRadius: '6px', border: '1px solid var(--ui-stroke-secondary)' }, children: `${l.event_type}: ${l.lesson}` })
                  )
                })
              ]
            })
          )
        ]
      }),

      // TAB: MASTER DATA (GSC, BING, PROJECTS, OLD POSTS, WEBSITE)
      tab === 'knowledge' && jsxs('div', {
        children: [
          jsxs('div', {
            style: { ...boxStyle, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' },
            children: [
              jsxs('div', {
                children: [
                  jsx('h3', { style: { margin: 0, fontSize: '14.5px' }, children: 'Per-Company Master Data & SEO Insights' }),
                  jsx('div', { style: { fontSize: '12px', color: 'var(--ui-text-tertiary)' }, children: 'Import GSC, Bing Console, Projects, Old Posts & Website snapshot per company.' })
                ]
              }),
              jsxs('div', {
                style: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' },
                children: [
                  jsx('select', {
                    style: { ...inputStyle, width: 'auto' },
                    value: activeKnowCid,
                    onChange: e => { setKCompany(e.target.value); setKProject('') },
                    children: companies.map(c => jsx('option', { key: c.id, value: c.id, children: c.name }))
                  }),
                  jsx('select', {
                    style: { ...inputStyle, width: 'auto' },
                    value: kProject,
                    onChange: e => setKProject(e.target.value),
                    children: [jsx('option', { value: '', children: 'Company-wide / All Projects' }), ...allProjects.filter(pr => pr.company_id === activeKnowCid).map(pr => jsx('option', { key: pr.id, value: String(pr.id), children: pr.title }))]
                  }),
                  jsx('button', {
                    type: 'button',
                    style: btnStyle(false),
                    onClick: () => activeKnowCid && runAction(() => ctx.rest(`/companies/${activeKnowCid}/sync-website`, { method: 'POST', body: { project_id: kProject ? parseInt(kProject, 10) : null } }), 'Website synced!'),
                    children: 'Sync Website'
                  })
                ]
              })
            ]
          }),
          jsxs('div', {
            style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '14px' },
            children: [
              jsxs('form', {
                style: boxStyle,
                onSubmit: e => {
                  e.preventDefault()
                  if (!activeKnowCid) return
                  runAction(async () => {
                    await ctx.rest(`/companies/${activeKnowCid}/import/${kSearchSource}`, { method: 'POST', body: { raw_text: kSearchRaw, project_id: kProject ? parseInt(kProject, 10) : null } })
                    setKSearchRaw('')
                  }, `Imported ${kSearchSource.toUpperCase()} insights!`)
                },
                children: [
                  jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Import GSC / Bing Console (CSV/JSON)' }),
                  jsx('select', {
                    style: inputStyle,
                    value: kSearchSource,
                    onChange: e => setKSearchSource(e.target.value),
                    children: [jsx('option', { value: 'gsc', children: 'Google Search Console' }), jsx('option', { value: 'bing', children: 'Bing Webmaster Console' })]
                  }),
                  jsx('label', { style: labelStyle, children: 'CSV or JSON rows *' }),
                  jsx('textarea', { style: { ...inputStyle, minHeight: '90px' }, required: true, value: kSearchRaw, placeholder: 'Query,Impressions,Clicks,CTR,Position,Page', onChange: e => setKSearchRaw(e.target.value) }),
                  jsx('button', { type: 'submit', style: { ...btnStyle(true), marginTop: '10px' }, children: 'Import Search Data' })
                ]
              }),
              jsxs('form', {
                style: boxStyle,
                onSubmit: e => {
                  e.preventDefault()
                  if (!activeKnowCid) return
                  runAction(async () => {
                    await ctx.rest(`/companies/${activeKnowCid}/import/projects`, { method: 'POST', body: { raw_text: kProjRaw } })
                    setKProjRaw('')
                  }, 'Projects imported!')
                },
                children: [
                  jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Import Projects / Case Studies (CSV/JSON)' }),
                  jsx('label', { style: labelStyle, children: 'title, client_domain, tech_stack, outcomes, keywords *' }),
                  jsx('textarea', { style: { ...inputStyle, minHeight: '115px' }, required: true, value: kProjRaw, placeholder: 'title,client_domain,tech_stack,outcomes,keywords', onChange: e => setKProjRaw(e.target.value) }),
                  jsx('button', { type: 'submit', style: { ...btnStyle(true), marginTop: '10px' }, children: 'Import Projects' })
                ]
              }),
              jsxs('form', {
                style: boxStyle,
                onSubmit: e => {
                  e.preventDefault()
                  if (!activeKnowCid) return
                  runAction(async () => {
                    await ctx.rest(`/companies/${activeKnowCid}/import/old-posts`, { method: 'POST', body: { raw_text: kOldRaw, default_platform: kOldPlat, project_id: kProject ? parseInt(kProject, 10) : null } })
                    setKOldRaw('')
                  }, 'Old posts imported (dedupe active)!')
                },
                children: [
                  jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Import Old Posts (Prevents Repetition)' }),
                  jsx('select', {
                    style: inputStyle,
                    value: kOldPlat,
                    onChange: e => setKOldPlat(e.target.value),
                    children: platforms.map(p => jsx('option', { key: p.id, value: p.id, children: p.name }))
                  }),
                  jsx('label', { style: labelStyle, children: 'platform, title, published_url, published_at *' }),
                  jsx('textarea', { style: { ...inputStyle, minHeight: '90px' }, required: true, value: kOldRaw, onChange: e => setKOldRaw(e.target.value) }),
                  jsx('button', { type: 'submit', style: { ...btnStyle(true), marginTop: '10px' }, children: 'Import Old Posts' })
                ]
              }),
              jsxs('div', {
                style: boxStyle,
                children: [
                  jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Ranked Topic Opportunities' }),
                  knowledge && jsxs('div', {
                    style: { marginBottom: '8px' },
                    children: [
                      jsx(Pill, { text: `Projects: ${knowledge.projects?.length || 0}` }),
                      jsx(Pill, { text: `GSC/Bing: ${knowledge.search_insights?.length || 0}` }),
                      jsx(Pill, { text: `Old Posts: ${knowledge.old_posts?.length || 0}` })
                    ]
                  }),
                  (knowledge?.opportunities || []).map((o, idx) =>
                    jsxs('div', {
                      key: idx,
                      style: { padding: '6px 8px', marginTop: '6px', borderRadius: '6px', border: '1px solid var(--ui-stroke-secondary)', fontSize: '12px' },
                      children: [jsx('b', { children: o.topic }), jsx('div', { style: { color: 'var(--ui-text-tertiary)' }, children: `${o.source_insight} · Score: ${o.score}` })]
                    })
                  )
                ]
              })
            ]
          })
        ]
      }),

      // TAB: DAILY POSTS & PUBLISHER
      tab === 'daily' && jsxs('div', {
        children: [
          jsxs('div', {
            style: { ...boxStyle, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' },
            children: [
              jsxs('div', {
                children: [
                  jsx('h3', { style: { margin: 0, fontSize: '14.5px' }, children: 'Daily Content Analyzer & Publisher' }),
                  jsx('div', { style: { fontSize: '12px', color: 'var(--ui-text-tertiary)' }, children: 'Non-duplicate daily drafts per platform with strict rate limits & anti-ban gating.' })
                ]
              }),
              jsxs('div', {
                style: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' },
                children: [
                  jsx('select', {
                    style: { ...inputStyle, width: 'auto' },
                    value: dGenCompany,
                    onChange: e => { setDGenCompany(e.target.value); setDGenProject('') },
                    children: [jsx('option', { value: '', children: 'All Active Companies' }), ...companies.map(c => jsx('option', { key: c.id, value: c.id, children: c.name }))]
                  }),
                  jsx('select', {
                    style: { ...inputStyle, width: 'auto' },
                    value: dGenProject,
                    onChange: e => setDGenProject(e.target.value),
                    children: [jsx('option', { value: '', children: 'All Projects (Isolated)' }), ...allProjects.filter(pr => !dGenCompany || pr.company_id === dGenCompany).map(pr => jsx('option', { key: pr.id, value: String(pr.id), children: pr.title }))]
                  }),
                  jsxs('label', {
                    style: { display: 'flex', alignItems: 'center', gap: '5px', fontSize: '12px' },
                    children: [jsx('input', { type: 'checkbox', checked: dAutoPub, onChange: e => setDAutoPub(e.target.checked) }), 'Auto-Publish opted-in APIs']
                  }),
                  jsx('button', {
                    type: 'button',
                    style: btnStyle(true),
                    onClick: () => runAction(() => ctx.rest('/analyze-daily', { method: 'POST', body: { company_id: dGenCompany || null, project_id: dGenProject ? parseInt(dGenProject, 10) : null, allow_auto_publish: dAutoPub } }), 'Daily analysis & drafts complete!'),
                    children: 'Run Daily Analysis & Generate'
                  })
                ]
              })
            ]
          }),
          jsxs('div', {
            style: { display: 'flex', gap: '8px', marginBottom: '12px', flexWrap: 'wrap' },
            children: [
              jsx('select', { style: { ...inputStyle, width: 'auto' }, value: dFilterCompany, onChange: e => { setDFilterCompany(e.target.value); setDFilterProject('') }, children: [jsx('option', { value: '', children: 'All Companies' }), ...companies.map(c => jsx('option', { key: c.id, value: c.id, children: c.name }))] }),
              jsx('select', { style: { ...inputStyle, width: 'auto' }, value: dFilterProject, onChange: e => setDFilterProject(e.target.value), children: [jsx('option', { value: '', children: 'All Projects' }), ...allProjects.filter(pr => !dFilterCompany || pr.company_id === dFilterCompany).map(pr => jsx('option', { key: pr.id, value: String(pr.id), children: pr.title }))] }),
              jsx('select', { style: { ...inputStyle, width: 'auto' }, value: dFilterStatus, onChange: e => setDFilterStatus(e.target.value), children: [jsx('option', { value: '', children: 'All Statuses' }), jsx('option', { value: 'draft', children: 'Draft' }), jsx('option', { value: 'approved', children: 'Approved' }), jsx('option', { value: 'published', children: 'Published' }), jsx('option', { value: 'rejected', children: 'Rejected' })] })
            ]
          }),
          dailyPosts.length === 0
            ? jsx('div', { style: { ...boxStyle, color: 'var(--ui-text-tertiary)', fontSize: '12.5px' }, children: 'No daily posts yet. Click "Run Daily Analysis & Generate" above.' })
            : dailyPosts.map(p => {
                const edit = postEdits[p.id] || { title: p.title, body: p.body }
                const canApi = p.compliance_mode === 'official_api' && p.credential_env_var
                return jsxs('div', {
                  key: p.id,
                  style: boxStyle,
                  children: [
                    jsxs('div', {
                      style: { display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '6px' },
                      children: [
                        jsxs('div', {
                          children: [
                            jsx('b', { children: `#${p.id} · ${p.company_name || p.company_id}` }),
                            p.project_title ? ' ' : '',
                            p.project_title ? jsx(Pill, { text: p.project_title, tone: 'good' }) : null,
                            ' ',
                            jsx(Pill, { text: p.platform }),
                            jsx(Pill, { text: p.compliance_mode, tone: p.compliance_mode === 'official_api' ? 'good' : 'warn' }),
                            jsx(Pill, { text: p.scheduled_date })
                          ]
                        }),
                        jsx(Pill, { text: p.status, tone: p.status === 'rejected' ? 'bad' : p.status === 'published' ? 'good' : 'warn' })
                      ]
                    }),
                    jsx('div', { style: { fontSize: '12px', color: 'var(--ui-text-tertiary)', marginTop: '4px' }, children: `Insight: ${p.source_insight}` }),
                    jsx('input', {
                      style: { ...inputStyle, marginTop: '8px', fontWeight: 600 },
                      readOnly: p.status === 'published',
                      value: edit.title,
                      onChange: ev => setPostEdits({ ...postEdits, [p.id]: { ...edit, title: ev.target.value } })
                    }),
                    jsx('textarea', {
                      style: { ...inputStyle, marginTop: '6px', minHeight: '95px' },
                      readOnly: p.status === 'published',
                      value: edit.body,
                      onChange: ev => setPostEdits({ ...postEdits, [p.id]: { ...edit, body: ev.target.value } })
                    }),
                    (p.status === 'draft' || p.status === 'approved') && jsxs('div', {
                      style: { display: 'flex', gap: '8px', flexWrap: 'wrap', marginTop: '8px' },
                      children: [
                        canApi && jsx('button', { type: 'button', style: btnStyle(true), onClick: () => runAction(() => ctx.rest(`/posts/${p.id}/approve`, { method: 'POST', body: { title: edit.title, body: edit.body, publish: true } }), 'Published via Official API!'), children: 'Approve & Publish API' }),
                        jsx('button', { type: 'button', style: btnStyle(!canApi), onClick: () => runAction(() => ctx.rest(`/posts/${p.id}/approve`, { method: 'POST', body: { title: edit.title, body: edit.body, publish: false } }), 'Draft approved!'), children: 'Approve Draft' }),
                        jsx('button', { type: 'button', style: btnStyle(false), onClick: () => { navigator.clipboard?.writeText(`${edit.title}\n\n${edit.body}`); host.notify({ kind: 'info', message: 'Copied draft!' }) }, children: 'Copy Draft' }),
                        jsx('button', { type: 'button', style: btnStyle(false), onClick: () => runAction(() => ctx.rest(`/posts/${p.id}/approve`, { method: 'POST', body: { title: edit.title, body: edit.body, mark_published: true } }), 'Marked posted & logged to Old Posts!'), children: 'Mark Posted' }),
                        jsx('button', { type: 'button', style: btnStyle(false), onClick: () => runAction(() => ctx.rest(`/posts/${p.id}/reject`, { method: 'POST', body: { reason: 'Rejected in desktop review' } }), 'Rejected & lesson saved!'), children: 'Reject & Learn' })
                      ]
                    })
                  ]
                })
              })
        ]
      }),

      // TAB: WHATSAPP INBOX & IT LEADS
      tab === 'whatsapp' && jsxs('div', {
        style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '14px' },
        children: [
          jsxs('form', {
            style: boxStyle,
            onSubmit: e => {
              e.preventDefault()
              const cid = waForm.company_id || firstCompanyId
              runAction(async () => {
                await ctx.rest('/webhooks/whatsapp', { method: 'POST', body: { ...waForm, company_id: cid } })
                setWaForm({ ...waForm, message_text: '' })
              }, 'WhatsApp lead routed & reply drafted!')
            },
            children: [
              jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Test Inbound WhatsApp Lead' }),
              jsx('label', { style: labelStyle, children: 'Company *' }),
              jsx('select', { style: inputStyle, value: waForm.company_id || firstCompanyId, onChange: e => setWaForm({ ...waForm, company_id: e.target.value }), children: companies.map(c => jsx('option', { key: c.id, value: c.id, children: c.name })) }),
              jsx('label', { style: labelStyle, children: 'Customer Phone *' }),
              jsx('input', { style: inputStyle, required: true, value: waForm.from_phone, placeholder: '+919876543210', onChange: e => setWaForm({ ...waForm, from_phone: e.target.value }) }),
              jsx('label', { style: labelStyle, children: 'Customer Name' }),
              jsx('input', { style: inputStyle, value: waForm.customer_name, onChange: e => setWaForm({ ...waForm, customer_name: e.target.value }) }),
              jsx('label', { style: labelStyle, children: 'Inbound Message *' }),
              jsx('textarea', { style: inputStyle, required: true, value: waForm.message_text, onChange: e => setWaForm({ ...waForm, message_text: e.target.value }) }),
              jsx('button', { type: 'submit', style: { ...btnStyle(true), marginTop: '10px' }, children: 'Route & Draft Reply' })
            ]
          }),
          jsxs('div', {
            style: boxStyle,
            children: [
              jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: `WhatsApp Inbox (${waMessages.length})` }),
              waMessages.length === 0
                ? jsx('div', { style: { fontSize: '12.5px', color: 'var(--ui-text-tertiary)' }, children: 'No WhatsApp messages yet.' })
                : waMessages.map(m => {
                    const replyVal = waEdits[m.id] ?? (m.final_reply || m.draft_reply)
                    return jsxs('div', {
                      key: m.id,
                      style: { ...boxStyle, padding: '10px' },
                      children: [
                        jsxs('div', {
                          style: { display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '6px' },
                          children: [
                            jsxs('div', { children: [jsx('b', { children: m.company_name || m.company_id }), m.project_title ? jsx(Pill, { text: m.project_title, tone: 'good' }) : null, jsx(Pill, { text: m.lead_category })] }),
                            jsx(Pill, { text: m.status, tone: m.status === 'replied' ? 'good' : 'warn' })
                          ]
                        }),
                        jsx('div', { style: { fontSize: '12px', color: 'var(--ui-text-tertiary)', marginTop: '4px' }, children: `${m.customer_name || m.from_phone} (${m.from_phone})` }),
                        jsx('div', { style: { fontSize: '12.5px', marginTop: '4px' }, children: m.message_text }),
                        jsx('textarea', { style: { ...inputStyle, marginTop: '6px', minHeight: '60px' }, readOnly: m.status === 'replied', value: replyVal, onChange: ev => setWaEdits({ ...waEdits, [m.id]: ev.target.value }) }),
                        m.status === 'pending' && jsxs('div', {
                          style: { display: 'flex', gap: '8px', marginTop: '6px' },
                          children: [
                            jsx('button', { type: 'button', style: btnStyle(true), onClick: () => runAction(() => ctx.rest(`/whatsapp/${m.id}/approve`, { method: 'POST', body: { edited_reply: replyVal, send_api: true } }), 'Sent via WhatsApp Cloud API!'), children: 'Approve & Send' }),
                            jsx('button', { type: 'button', style: btnStyle(false), onClick: () => runAction(() => ctx.rest(`/whatsapp/${m.id}/approve`, { method: 'POST', body: { edited_reply: replyVal, send_api: false } }), 'Draft approved!'), children: 'Approve Draft' }),
                            jsx('button', { type: 'button', style: btnStyle(false), onClick: () => runAction(() => ctx.rest(`/whatsapp/${m.id}/ignore`, { method: 'POST', body: {} }), 'Ignored'), children: 'Ignore' })
                          ]
                        })
                      ]
                    })
                  })
            ]
          })
        ]
      }),

      // TAB: SYSTEM HEALTH & WATCHDOG
      tab === 'health' && jsxs('div', {
        style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '14px' },
        children: [
          jsxs('div', {
            style: boxStyle,
            children: [
              jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Watchdog: Account & Token Health' }),
              health && jsxs('div', {
                style: { marginBottom: '10px' },
                children: [
                  jsx(Pill, { text: `LLM: ${health.llm_configured ? 'Ready' : 'Offline Fallback'}`, tone: health.llm_configured ? 'good' : 'warn' }),
                  jsx(Pill, { text: `Healthy: ${health.healthy_accounts}`, tone: 'good' }),
                  jsx(Pill, { text: `Warnings: ${health.warning_accounts}`, tone: health.warning_accounts > 0 ? 'warn' : 'good' })
                ]
              }),
              (health?.accounts || []).map(a =>
                jsxs('div', {
                  key: a.account_id,
                  style: { padding: '6px 0', borderBottom: '1px solid var(--ui-stroke-secondary)', fontSize: '12px' },
                  children: [
                    jsx('b', { children: `${a.company_name}${a.project_title ? ` [${a.project_title}]` : ''}` }),
                    ` · ${a.platform} · ${a.account_handle} `,
                    jsx(Pill, { text: `${a.published_today}/${a.daily_cap}`, tone: a.status === 'healthy' ? 'good' : 'warn' }),
                    a.issues?.length ? jsx('div', { style: { color: 'var(--ui-status-error)' }, children: a.issues.join('; ') }) : null
                  ]
                })
              )
            ]
          }),
          jsxs('div', {
            style: boxStyle,
            children: [
              jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Recent Automated & One-Click Runs' }),
              (health?.recent_runs || []).map(r =>
                jsxs('div', {
                  key: r.id,
                  style: { padding: '6px 0', borderBottom: '1px solid var(--ui-stroke-secondary)', fontSize: '12px' },
                  children: [
                    jsx('b', { children: `${r.run_type} (${r.scope})` }),
                    ' ',
                    jsx(Pill, { text: r.status, tone: 'good' }),
                    jsx('div', { style: { color: 'var(--ui-text-tertiary)' }, children: `${r.started_at} · Created: ${r.summary?.total_created ?? 0}, Files: ${r.summary?.files_synced ?? 0}` })
                  ]
                })
              )
            ]
          })
        ]
      }),

      // TAB: ACCOUNTS & COMMUNITIES
      tab === 'accounts' && jsxs('div', {
        children: [
          jsxs('div', {
            style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '14px' },
            children: [
              jsxs('form', {
                style: boxStyle,
                onSubmit: e => {
                  e.preventDefault()
                  const cid = aForm.company_id || firstCompanyId
                  runAction(async () => {
                    await ctx.rest('/accounts', { method: 'POST', body: { ...aForm, company_id: cid, project_id: aForm.project_id ? parseInt(aForm.project_id, 10) : null } })
                    setAForm({ ...aForm, account_handle: '', credential_env_var: '' })
                  }, 'Account bound strictly to company!')
                },
                children: [
                  jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Connect Social Account' }),
                  jsx('label', { style: labelStyle, children: 'Company *' }),
                  jsx('select', { style: inputStyle, value: aForm.company_id || firstCompanyId, onChange: e => setAForm({ ...aForm, company_id: e.target.value, project_id: '' }), children: companies.map(c => jsx('option', { key: c.id, value: c.id, children: c.name })) }),
                  jsx('label', { style: labelStyle, children: 'Bind to Specific Project (optional)' }),
                  jsx('select', { style: inputStyle, value: aForm.project_id, onChange: e => setAForm({ ...aForm, project_id: e.target.value }), children: [jsx('option', { value: '', children: 'Company-wide (All Projects)' }), ...allProjects.filter(pr => pr.company_id === (aForm.company_id || firstCompanyId)).map(pr => jsx('option', { key: pr.id, value: String(pr.id), children: pr.title }))] }),
                  jsx('label', { style: labelStyle, children: 'Platform *' }),
                  jsx('select', { style: inputStyle, value: aForm.platform, onChange: e => setAForm({ ...aForm, platform: e.target.value }), children: platforms.map(p => jsx('option', { key: p.id, value: p.id, children: p.name })) }),
                  jsx('label', { style: labelStyle, children: 'Account Handle *' }),
                  jsx('input', { style: inputStyle, required: true, value: aForm.account_handle, onChange: e => setAForm({ ...aForm, account_handle: e.target.value }) }),
                  jsx('label', { style: labelStyle, children: 'Mode' }),
                  jsx('select', { style: inputStyle, value: aForm.auth_mode, onChange: e => setAForm({ ...aForm, auth_mode: e.target.value }), children: [jsx('option', { value: 'manual_assist', children: 'Human-Assisted Approval' }), jsx('option', { value: 'official_api', children: 'Official API' })] }),
                  jsx('label', { style: labelStyle, children: 'Credential Env Var Name (optional)' }),
                  jsx('input', { style: inputStyle, value: aForm.credential_env_var, placeholder: 'e.g. CO1_DEVTO_KEY', onChange: e => setAForm({ ...aForm, credential_env_var: e.target.value }) }),
                  jsx('label', { style: labelStyle, children: 'Target ID (Page ID / Org URN / Board ID / WA Phone ID)' }),
                  jsx('input', { style: inputStyle, value: aForm.target_identifier, onChange: e => setAForm({ ...aForm, target_identifier: e.target.value }) }),
                  jsx('label', { style: labelStyle, children: 'Daily Post Cap' }),
                  jsx('input', { style: inputStyle, type: 'number', min: 1, max: 10, value: aForm.daily_post_cap, onChange: e => setAForm({ ...aForm, daily_post_cap: parseInt(e.target.value || '1', 10) }) }),
                  jsxs('label', { style: { display: 'flex', alignItems: 'center', gap: '6px', marginTop: '8px', fontSize: '12px' }, children: [jsx('input', { type: 'checkbox', checked: aForm.auto_publish, onChange: e => setAForm({ ...aForm, auto_publish: e.target.checked }) }), 'Allow Auto-Publish (Official API only)'] }),
                  jsx('button', { type: 'submit', style: { ...btnStyle(true), marginTop: '10px' }, children: 'Bind Account' })
                ]
              }),
              jsxs('form', {
                style: boxStyle,
                onSubmit: e => {
                  e.preventDefault()
                  const cid = mForm.company_id || firstCompanyId
                  runAction(async () => {
                    await ctx.rest('/communities', { method: 'POST', body: { ...mForm, company_id: cid } })
                    setMForm({ ...mForm, name: '', url: '', rules_notes: '' })
                  }, 'Community added!')
                },
                children: [
                  jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Add Authorized Group / Community' }),
                  jsx('label', { style: labelStyle, children: 'Company *' }),
                  jsx('select', { style: inputStyle, value: mForm.company_id || firstCompanyId, onChange: e => setMForm({ ...mForm, company_id: e.target.value }), children: companies.map(c => jsx('option', { key: c.id, value: c.id, children: c.name })) }),
                  jsx('label', { style: labelStyle, children: 'Platform *' }),
                  jsx('select', { style: inputStyle, value: mForm.platform, onChange: e => setMForm({ ...mForm, platform: e.target.value }), children: platforms.map(p => jsx('option', { key: p.id, value: p.id, children: p.name })) }),
                  jsx('label', { style: labelStyle, children: 'Community / Group Name *' }),
                  jsx('input', { style: inputStyle, required: true, value: mForm.name, onChange: e => setMForm({ ...mForm, name: e.target.value }) }),
                  jsx('label', { style: labelStyle, children: 'Rules / Notes' }),
                  jsx('input', { style: inputStyle, value: mForm.rules_notes, onChange: e => setMForm({ ...mForm, rules_notes: e.target.value }) }),
                  jsx('button', { type: 'submit', style: { ...btnStyle(true), marginTop: '10px' }, children: 'Add Community' })
                ]
              })
            ]
          }),
          jsxs('div', {
            style: boxStyle,
            children: [
              jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: `Connected Accounts (${accounts.length})` }),
              accounts.map(a =>
                jsxs('div', {
                  key: a.id,
                  style: { padding: '6px 0', borderBottom: '1px solid var(--ui-stroke-secondary)', fontSize: '12.5px' },
                  children: [jsx('b', { children: compName(a.company_id) }), ` · ${a.platform} · ${a.account_handle} `, jsx(Pill, { text: a.auth_mode })]
                })
              )
            ]
          }),
          jsxs('div', {
            style: boxStyle,
            children: [
              jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: `Joined Communities (${communities.length})` }),
              communities.map(m =>
                jsxs('div', {
                  key: m.id,
                  style: { padding: '6px 0', borderBottom: '1px solid var(--ui-stroke-secondary)', fontSize: '12.5px' },
                  children: [jsx('b', { children: compName(m.company_id) }), ` · ${m.platform} · ${m.name} `, jsx('span', { style: { color: 'var(--ui-text-tertiary)' }, children: m.rules_notes })]
                })
              )
            ]
          })
        ]
      }),

      // TAB: ANALYZE & MATCH
      tab === 'analyze' && jsxs('div', {
        style: { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '14px' },
        children: [
          jsxs('form', {
            style: boxStyle,
            onSubmit: e => {
              e.preventDefault()
              runAction(async () => {
                const res = await ctx.rest('/analyze', { method: 'POST', body: zForm })
                setAnalyzeOut(res)
              }, 'Analysis complete!')
            },
            children: [
              jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Analyze Discussion & Auto-Match' }),
              jsx('label', { style: labelStyle, children: 'Platform *' }),
              jsx('select', { style: inputStyle, value: zForm.platform, onChange: e => setZForm({ ...zForm, platform: e.target.value }), children: platforms.map(p => jsx('option', { key: p.id, value: p.id, children: p.name })) }),
              jsx('label', { style: labelStyle, children: 'Community Name' }),
              jsx('input', { style: inputStyle, value: zForm.community_name, onChange: e => setZForm({ ...zForm, community_name: e.target.value }) }),
              jsx('label', { style: labelStyle, children: 'Company (optional — Auto-Match by default)' }),
              jsx('select', {
                style: inputStyle,
                value: zForm.company_id,
                onChange: e => setZForm({ ...zForm, company_id: e.target.value }),
                children: [jsx('option', { value: '', children: 'Auto-Match Best Company & Product' }), ...companies.map(c => jsx('option', { key: c.id, value: c.id, children: c.name }))]
              }),
              jsx('label', { style: labelStyle, children: 'Thread Title *' }),
              jsx('input', { style: inputStyle, required: true, value: zForm.thread_title, onChange: e => setZForm({ ...zForm, thread_title: e.target.value }) }),
              jsx('label', { style: labelStyle, children: 'Question / Discussion Text *' }),
              jsx('textarea', { style: inputStyle, required: true, value: zForm.inbound_message, onChange: e => setZForm({ ...zForm, inbound_message: e.target.value }) }),
              jsx('label', { style: labelStyle, children: 'Thread URL (optional)' }),
              jsx('input', { style: inputStyle, value: zForm.thread_url, onChange: e => setZForm({ ...zForm, thread_url: e.target.value }) }),
              jsx('button', { type: 'submit', style: { ...btnStyle(true), marginTop: '10px' }, children: 'Match & Draft Reply' })
            ]
          }),
          jsxs('div', {
            style: boxStyle,
            children: [
              jsx('h3', { style: { margin: '0 0 8px', fontSize: '14.5px' }, children: 'Match Result' }),
              !analyzeOut
                ? jsx('div', { style: { color: 'var(--ui-text-tertiary)', fontSize: '12.5px' }, children: 'Submit a thread on the left to match company/product and queue a compliant reply.' })
                : !analyzeOut.matched
                  ? jsxs('div', { children: [jsx(Pill, { text: 'No Match (Skipped)', tone: 'warn' }), jsx('p', { children: analyzeOut.reason })] })
                  : jsxs('div', {
                      children: [
                        jsx(Pill, { text: `Matched: ${analyzeOut.matched_company.name}`, tone: 'good' }),
                        analyzeOut.matched_product ? jsx(Pill, { text: analyzeOut.matched_product.name }) : null,
                        jsx('p', { style: { fontSize: '12px', color: 'var(--ui-text-tertiary)' }, children: analyzeOut.engagement.match_reason }),
                        jsx('pre', { style: { whiteSpace: 'pre-wrap', fontFamily: 'inherit', fontSize: '12.5px', padding: '10px', borderRadius: '8px', border: '1px solid var(--ui-stroke-secondary)' }, children: analyzeOut.engagement.draft_reply })
                      ]
                    })
            ]
          })
        ]
      }),

      // TAB: APPROVAL QUEUE
      tab === 'queue' && jsxs('div', {
        style: boxStyle,
        children: [
          jsxs('div', {
            style: { display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px', marginBottom: '12px' },
            children: [
              jsx('h3', { style: { margin: 0, fontSize: '14.5px' }, children: 'Approval Queue & Engagement History' }),
              jsxs('div', {
                style: { display: 'flex', gap: '8px' },
                children: [
                  jsx('select', {
                    style: { ...inputStyle, width: 'auto' },
                    value: filterCompany,
                    onChange: e => setFilterCompany(e.target.value),
                    children: [jsx('option', { value: '', children: 'All Companies' }), ...companies.map(c => jsx('option', { key: c.id, value: c.id, children: c.name }))]
                  }),
                  jsx('select', {
                    style: { ...inputStyle, width: 'auto' },
                    value: filterStatus,
                    onChange: e => setFilterStatus(e.target.value),
                    children: [
                      jsx('option', { value: '', children: 'All Statuses' }),
                      jsx('option', { value: 'pending_approval', children: 'Pending' }),
                      jsx('option', { value: 'approved', children: 'Approved' }),
                      jsx('option', { value: 'sent', children: 'Sent' }),
                      jsx('option', { value: 'rejected', children: 'Rejected' })
                    ]
                  })
                ]
              })
            ]
          }),
          engagements.length === 0
            ? jsx('div', { style: { color: 'var(--ui-text-tertiary)', fontSize: '12.5px' }, children: 'No engagements yet.' })
            : engagements.map(e => {
                const draftVal = draftEdits[e.id] ?? (e.final_reply || e.draft_reply)
                return jsxs('div', {
                  key: e.id,
                  style: boxStyle,
                  children: [
                    jsxs('div', {
                      style: { display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '6px' },
                      children: [
                        jsxs('div', {
                          children: [
                            jsx('b', { children: `#${e.id} · ${e.company_name || e.company_id}` }),
                            ' ',
                            jsx(Pill, { text: e.platform }),
                            e.account_handle ? jsx(Pill, { text: e.account_handle, tone: 'good' }) : jsx(Pill, { text: 'No account', tone: 'warn' })
                          ]
                        }),
                        jsx(Pill, { text: e.status, tone: e.status === 'rejected' ? 'bad' : e.status === 'pending_approval' ? 'warn' : 'good' })
                      ]
                    }),
                    jsx('div', { style: { marginTop: '6px', fontWeight: 600, fontSize: '13px' }, children: e.thread_title }),
                    jsx('div', { style: { fontSize: '12px', color: 'var(--ui-text-tertiary)', marginTop: '3px' }, children: e.match_reason }),
                    jsx('textarea', {
                      style: { ...inputStyle, marginTop: '8px', minHeight: '72px' },
                      readOnly: e.status !== 'pending_approval',
                      value: draftVal,
                      onChange: ev => setDraftEdits({ ...draftEdits, [e.id]: ev.target.value })
                    }),
                    e.status === 'pending_approval' && jsxs('div', {
                      style: { display: 'flex', gap: '8px', marginTop: '8px' },
                      children: [
                        jsx('button', {
                          type: 'button',
                          style: btnStyle(true),
                          onClick: () => runAction(() => ctx.rest(`/engagements/${e.id}/approve`, { method: 'POST', body: { edited_reply: draftVal } }), 'Approved & feedback learned!'),
                          children: 'Approve & Learn'
                        }),
                        jsx('button', {
                          type: 'button',
                          style: btnStyle(false),
                          onClick: () => runAction(() => ctx.rest(`/engagements/${e.id}/reject`, { method: 'POST', body: { reason: 'Rejected in desktop review' } }), 'Rejected & lesson saved!'),
                          children: 'Reject & Learn'
                        })
                      ]
                    })
                  ]
                })
              })
        ]
      })
    ]
  })
}

export default {
  id: 'community-hub',
  name: 'Community Hub',
  register(ctx) {
    ctx.registerMany([
      {
        id: 'page',
        area: ROUTES_AREA,
        data: { path: ROUTE },
        render: () => jsx(CommunityHubPage, { ctx })
      },
      {
        id: 'nav',
        area: SIDEBAR_NAV_AREA,
        data: { path: ROUTE, label: 'Community Hub', codicon: 'organization' }
      },
      {
        id: 'palette-open',
        area: PALETTE_AREA,
        data: {
          id: 'community-hub.open',
          label: 'Open Community Engagement Hub',
          keywords: ['community', 'hub', 'social', 'company', 'agents'],
          run: () => host.navigate(ROUTE)
        }
      },
      {
        id: 'status-chip',
        area: STATUSBAR_AREAS.right,
        order: 115,
        render: () => jsx(StatusChip, { ctx })
      }
    ])
  }
}
