// Fit on free-flight particle transitions. See Flight.py and flight.json.
float3 flightDisplacement(float3 initial,float3 increment,float dt){
    return dt*(9.999980927e-01f*initial+5.005142689e-01f*increment);
}
