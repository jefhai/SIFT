inline Transfer fitted(int d){
    if(d==3)return {1.14f,0.9f,0.65f,1.0f};
    if(d==2)return {1.14f,0.9f,0.65f,1.0f};
    throw runtime_error("Unsupported dimension");
}
