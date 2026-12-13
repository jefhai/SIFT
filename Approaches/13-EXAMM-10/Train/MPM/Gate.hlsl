// Quantile-calibrated prefilter. All speeds use encoded units per sample.
bool activeNode(float own,float nearby,float gap,float tool){
    return max(max(own,nearby),tool)>1.216217130e-02f;
}
