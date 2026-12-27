import React, { useEffect, useState } from 'react';
import {
  Apple,
  Beef,
  Coffee,
  Cookie,
  Croissant,
  Egg,
  Milk,
  ShoppingBasket,
  Sparkles,
  Wheat,
} from 'lucide-react';

export interface ProductMediaProps {
  src?: string | null;
  alt: string;
  categorySlug?: string;
  className?: string;
  imgClassName?: string;
}

function getFallbackStyle(slug?: string): {
  bg: string;
  iconColor: string;
  icon: React.ReactNode;
} {
  const s = (slug || '').toLowerCase();
  if (s.includes('meva') || s.includes('sabzavot') || s.includes('fruit') || s.includes('veg')) {
    return {
      bg: 'from-emerald-50 to-green-100',
      iconColor: 'text-emerald-600',
      icon: <Apple className="h-12 w-12 stroke-[1.6]" />,
    };
  }
  if (s.includes('sut') || s.includes('dairy') || s.includes('milk')) {
    return {
      bg: 'from-sky-50 to-blue-100',
      iconColor: 'text-sky-600',
      icon: <Milk className="h-12 w-12 stroke-[1.6]" />,
    };
  }
  if (s.includes('non') || s.includes('bakery') || s.includes('bread')) {
    return {
      bg: 'from-amber-50 to-orange-100',
      iconColor: 'text-amber-600',
      icon: <Croissant className="h-12 w-12 stroke-[1.6]" />,
    };
  }
  if (s.includes('gosht') || s.includes('meat') || s.includes('tovuq')) {
    return {
      bg: 'from-rose-50 to-red-100',
      iconColor: 'text-rose-600',
      icon: <Beef className="h-12 w-12 stroke-[1.6]" />,
    };
  }
  if (s.includes('ichimlik') || s.includes('drink') || s.includes('choy') || s.includes('qahva')) {
    return {
      bg: 'from-teal-50 to-cyan-100',
      iconColor: 'text-teal-600',
      icon: <Coffee className="h-12 w-12 stroke-[1.6]" />,
    };
  }
  if (s.includes('shirin') || s.includes('snack') || s.includes('sweet')) {
    return {
      bg: 'from-amber-50 to-yellow-100',
      iconColor: 'text-amber-700',
      icon: <Cookie className="h-12 w-12 stroke-[1.6]" />,
    };
  }
  if (s.includes('tuxum') || s.includes('egg')) {
    return {
      bg: 'from-orange-50 to-amber-100',
      iconColor: 'text-orange-600',
      icon: <Egg className="h-12 w-12 stroke-[1.6]" />,
    };
  }
  if (s.includes('don') || s.includes('oziq') || s.includes('grocery') || s.includes('yorma')) {
    return {
      bg: 'from-lime-50 to-emerald-100',
      iconColor: 'text-lime-700',
      icon: <Wheat className="h-12 w-12 stroke-[1.6]" />,
    };
  }
  if (s.includes('gigiyena') || s.includes('toza') || s.includes('clean')) {
    return {
      bg: 'from-indigo-50 to-sky-100',
      iconColor: 'text-indigo-600',
      icon: <Sparkles className="h-12 w-12 stroke-[1.6]" />,
    };
  }
  return {
    bg: 'from-emerald-50 to-slate-100',
    iconColor: 'text-emerald-700',
    icon: <ShoppingBasket className="h-12 w-12 stroke-[1.6]" />,
  };
}

export const ProductMedia: React.FC<ProductMediaProps> = ({
  src,
  alt,
  categorySlug,
  className = '',
  imgClassName = '',
}) => {
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setFailed(false);
  }, [src]);

  if (!src || failed) {
    const fallback = getFallbackStyle(categorySlug);
    return (
      <div
        className={[
          'flex items-center justify-center bg-gradient-to-br relative overflow-hidden',
          fallback.bg,
          className,
        ].join(' ')}
        role="img"
        aria-label={alt}
      >
        <div
          className="absolute -right-4 -top-4 h-20 w-20 rounded-full bg-white/40"
          aria-hidden="true"
        />
        <div
          className="absolute -bottom-5 -left-5 h-24 w-24 rounded-full bg-white/30"
          aria-hidden="true"
        />
        <div className={`relative z-10 flex flex-col items-center gap-1 ${fallback.iconColor}`}>
          {fallback.icon}
        </div>
      </div>
    );
  }

  return (
    <div className={`overflow-hidden bg-slate-100 ${className}`}>
      <img
        src={src}
        alt={alt}
        loading="lazy"
        onError={() => setFailed(true)}
        className={`h-full w-full object-cover transition-transform duration-300 group-hover:scale-105 ${imgClassName}`}
      />
    </div>
  );
};
