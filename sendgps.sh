PI_IP="192.168.248.48"
PI_PORT="5000"

while true
do
    loc=$(termux-location -p gps)

    lat=$(echo "$loc" | jq -r '.latitude')
    lon=$(echo "$loc" | jq -r '.longitude')
    elev=$(echo "$loc" | jq -r '.altitude')

    curl -X POST \
        -d "lat=$lat" \
        -d "lon=$lon" \
        -d "elevation=$elev" \
        http://$PI_IP:$PI_PORT/gps

    sleep 1
done
