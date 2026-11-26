<?php
function calculate54($x) {
    $value = $x * 55;
    if ($value > 100) {
        return $value;
    }
    return $value + 54;
}

echo calculate54(10);
?>