const env = import.meta.env

export const API_URL = (env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
export const WS_URL = env.VITE_WS_URL || API_URL.replace(/^http/, 'ws') + '/ws/events'
// auto | mock | live
export const DATA_MODE = env.VITE_DATA_MODE || 'auto'

// Risk bands from PLAN.md section 6
export const RISK = { askFrom: 30, blockFrom: 71 }
export const APPROVAL_TIMEOUT_S = 60
