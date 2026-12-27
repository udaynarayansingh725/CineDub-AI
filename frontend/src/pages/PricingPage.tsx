import { Check } from 'lucide-react';
import { Link } from 'react-router-dom';

const PLANS = [
  {
    name: 'Starter',
    price: '$0',
    desc: 'For testing short clips & evaluation',
    features: ['30 minutes / month', '1080p stream copy', '12 languages', 'SRT & VTT subtitles'],
  },
  {
    name: 'Creator',
    price: '$29',
    desc: 'For YouTubers & indie filmmakers',
    highlight: true,
    features: ['300 minutes / month', '4K lossless stream copy', 'Multi-speaker AI voices', 'Background preservation'],
  },
  {
    name: 'Studio',
    price: '$99',
    desc: 'For full-length feature movies',
    features: ['1,500 minutes / month', 'Priority GPU workers', 'Demucs separation', 'API & team access'],
  },
];

export function PricingPage() {
  return (
    <div className="space-y-10 py-6">
      <div className="text-center space-y-2">
        <h1 className="text-4xl font-extrabold text-white">Simple, Transparent Pricing</h1>
        <p className="text-sm text-slate-400">Scale from indie shorts to full-length 4K cinema dubbing.</p>
      </div>
      <div className="grid gap-6 md:grid-cols-3">
        {PLANS.map((plan) => (
          <div
            key={plan.name}
            className={`glass-card flex flex-col justify-between rounded-3xl p-8 ${
              plan.highlight ? '!border-violet-500 ring-1 ring-violet-500/40' : ''
            }`}
          >
            <div>
              <h2 className="text-xl font-bold text-white">{plan.name}</h2>
              <p className="mt-1 text-xs text-slate-400">{plan.desc}</p>
              <div className="mt-6 text-4xl font-extrabold text-white">
                {plan.price}
                <span className="text-sm font-normal text-slate-400"> / mo</span>
              </div>
              <ul className="mt-6 space-y-3 text-sm text-slate-300">
                {plan.features.map((f) => (
                  <li key={f} className="flex items-center gap-2">
                    <Check className="h-4 w-4 text-emerald-400" />
                    {f}
                  </li>
                ))}
              </ul>
            </div>
            <Link to="/register" className={`${plan.highlight ? 'btn-primary' : 'btn-secondary'} mt-8 w-full`}>
              Get Started
            </Link>
          </div>
        ))}
      </div>
    </div>
  );
}
