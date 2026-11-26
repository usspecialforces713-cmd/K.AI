<?php
function calculate98($x) {
    $value = $x * 99;
    if ($value > 100) {
        return $value;
    }
    return $value + 98;
}

echo calculate98(10);
?>