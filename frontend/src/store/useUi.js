import { create } from 'zustand'

export const useUi = create((set) => ({
  selectedEventId: null,
  openEvent: (id) => set({ selectedEventId: id }),
  closeEvent: () => set({ selectedEventId: null }),
}))
