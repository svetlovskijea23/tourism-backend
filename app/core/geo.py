"""Чистые геофункции (без зависимостей от FastAPI/MongoDB). Порядок координат везде [lon, lat]."""
import math

# (min_lon, min_lat, max_lon, max_lat) — прямоугольник, ограничивающий Беларусь
BELARUS_BBOX = (23.1, 51.2, 32.8, 56.2)


def in_belarus(lon: float, lat: float) -> bool:
    min_lon, min_lat, max_lon, max_lat = BELARUS_BBOX
    return min_lon <= lon <= max_lon and min_lat <= lat <= max_lat


def clamp_bbox(min_lon: float, min_lat: float, max_lon: float, max_lat: float):
    """Обрезает запрошенную область по границам Беларуси. None, если пересечения нет."""
    b = BELARUS_BBOX
    a1, b1, a2, b2 = max(min_lon, b[0]), max(min_lat, b[1]), min(max_lon, b[2]), min(max_lat, b[3])
    if a1 >= a2 or b1 >= b2:
        return None
    return a1, b1, a2, b2


def bbox_polygon(min_lon: float, min_lat: float, max_lon: float, max_lat: float, step: float = 0.25):
    """Кольцо GeoJSON-полигона для прямоугольника на карте.

    В MongoDB рёбра полигона — дуги больших кругов, а не параллели, поэтому верхнее и нижнее
    рёбра «выгибаются». Чтобы граница совпадала с рамкой карты, горизонтальные рёбра
    разбиваются на отрезки не длиннее `step` градусов (отклонение — единицы метров).
    Обход против часовой стрелки, кольцо замкнуто.
    """
    n = max(1, math.ceil((max_lon - min_lon) / step))
    xs = [min_lon + (max_lon - min_lon) * i / n for i in range(n + 1)]
    return [[x, min_lat] for x in xs] + [[x, max_lat] for x in reversed(xs)] + [[xs[0], min_lat]]
