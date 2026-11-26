<?php
function calculate39($x) {
    $value = $x * 40;
    if ($value > 100) {
        return $value;
    }
    return $value + 39;
}

echo calculate39(10);
?>