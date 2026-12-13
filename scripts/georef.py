"""Use the municipal dataset's WGS 84 (ITRF00) to NAD83 datum convention.

PROJ authority operation ESRI:108190, WGS_1984_(ITRF00)_To_NAD_1983.
Esri, ArcGIS Pro Geographic Transformation Tables, geographic_transformations.pdf
https://pro.arcgis.com/en/pro-app/latest/help/mapping/properties/pdf/geographic_transformations.pdf
This is a defined operation, not a fit to the validation points. The WGS 84
realizations and capture epochs of individual OSM and Microsoft features are
unknown. Projection alone does not imply surveying accuracy.
"""
import shapely
from pyproj import Transformer

DATUM = Transformer.from_pipeline('ESRI:108190')
GRID = Transformer.from_crs(4269, 26915, always_xy=False)


def utm(lon, lat):
    """Longitude, latitude in degrees to NAD83 UTM 15N easting, northing."""
    return GRID.transform(*DATUM.transform(lat, lon))


def wgs84(easting, northing):
    """The inverse operation. Returns longitude, latitude in degrees."""
    lat, lon = GRID.transform(easting, northing, direction='INVERSE')
    lat, lon = DATUM.transform(lat, lon, direction='INVERSE')
    return lon, lat


def project(frame):
    """Project a WGS 84 GeoDataFrame while preserving its index and attributes."""
    if frame.crs.to_epsg() == 26915:
        return frame.copy()
    if frame.crs.to_epsg() != 4326:
        raise ValueError('Expected WGS 84 longitude/latitude')
    data = shapely.transform(frame.geometry.array, utm, interleaved=False)
    return frame.set_geometry(data, crs=26915)


if __name__ == '__main__':
    import numpy as np
    # Same city centerline OBJECTID=3 vertex, requested at outSR=4326 & 26915.
    source = -94.23336695853851, 36.37191385494364
    expected = 389361.92132573144, 4025905.9369491134
    actual = utm(*source)
    assert np.allclose(actual, expected, atol=0.001, rtol=0)
    assert np.allclose(wgs84(*actual), source, atol=1e-8, rtol=0)
    print('ESRI:108190 city datum check passed', actual)
