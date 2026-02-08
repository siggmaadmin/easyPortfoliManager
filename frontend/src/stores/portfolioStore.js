import { create } from 'zustand';
import { persist } from 'zustand/middleware';

const usePortfolioStore = create(
  persist(
    (set) => ({
      portfolios: [],
      selectedPortfolio: null,
      selectedMarket: 'US',

      setPortfolios: (portfolios) => set({ portfolios }),

      setPortfolio: (portfolio) => set({ selectedPortfolio: portfolio }),

      setMarket: (market) => set({ selectedMarket: market }),

      addPortfolio: (portfolio) =>
        set((state) => ({
          portfolios: [...state.portfolios, portfolio],
        })),

      updatePortfolio: (id, updates) =>
        set((state) => ({
          portfolios: state.portfolios.map((p) =>
            p.id === id ? { ...p, ...updates } : p
          ),
          selectedPortfolio:
            state.selectedPortfolio?.id === id
              ? { ...state.selectedPortfolio, ...updates }
              : state.selectedPortfolio,
        })),

      removePortfolio: (id) =>
        set((state) => ({
          portfolios: state.portfolios.filter((p) => p.id !== id),
          selectedPortfolio:
            state.selectedPortfolio?.id === id ? null : state.selectedPortfolio,
        })),
    }),
    {
      name: 'portfolio-storage',
    }
  )
);

export default usePortfolioStore;
